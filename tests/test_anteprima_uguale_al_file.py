"""Quello che vedi in anteprima e' quello che poi giochi.

Obiettivo chiesto il 19/09: il calcolo e il posizionamento dei colpi devono
essere identici fra l'anteprima nel tool (dopo aver sistemato i valori) e il
file di coreografia che finisce nel workout in VR.

Prima erano due chiamate gemelle in due file diversi, da tenere in sincrono
a mano - e non lo erano:

  - il PRESET scelto col cursore non arrivava a nessuno dei due: l'anteprima
    usava DEFAULT_PRESET fisso, e l'elenco passato alla generazione non
    conteneva affatto la chiave `preset`;
  - il ripiego del gap minimo era 170 scritto a mano nell'anteprima contro
    la manopola `soglia_fra_i_tuoi_colpi_ms` nella generazione, quindi
    muovere quella manopola separava i due.

Adesso decide una funzione sola, `boxvr_generator.coreografia_del_brano`.
Questo controllo pretende che resti cosi': se qualcuno domani ricostruisce
la logica da una parte, qui si vede.
"""
import inspect
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
sys.path.insert(0, RADICE)

import boxvr_choreo as choreo          # noqa: E402
import boxvr_generator as gen          # noqa: E402

ok = fail = 0


def check(desc, cond, dettaglio=''):
    global ok, fail
    if cond:
        ok += 1
        print('  OK   %s' % desc)
    else:
        fail += 1
        print('  FAIL %s' % desc)
    if dettaglio:
        print('         %s' % dettaglio)


def beats_finti(n=400, bpm=120.0):
    passo = 60.0 / bpm
    return [{'_triggerTime': i * passo, '_beatLength': passo,
             '_beatInBar': (i % 4) + 1, '_index': i, '_bpm': bpm}
            for i in range(n)]


def analisi_finta():
    beats = beats_finti()
    durata = beats[-1]['_triggerTime']
    return {
        'beats': beats, 'name': 'Prova', 'artist': 'Test',
        'duration': durata, 'bpm': 120.0, 'sr': 44100,
        # i segmenti servono completi: build_move_actions legge _index,
        # _startBeatIndex, _numBeats e _energyLevel, non 'start'/'energy'
        'segs': [{'_index': 0, '_startTime': 0.0, '_length': durata,
                  '_startBeatIndex': 0, '_numBeats': len(beats),
                  '_energyLevel': 2}],
        'bars': [], 'bar_score': [], 'rhythm_events': [],
        'rhythm_density': None,
        'onsets': [b['_triggerTime'] for b in beats[::4]],
    }


def istanti(azioni):
    return [(round(float(a['startTime']), 4), a['moveType'], a['moveChannel'])
            for a in sorted(azioni, key=lambda x: x['startTime'])]


def main():
    print('\n--- una sola funzione decide ---')
    sorgente_gt = inspect.getsource(gen.generate_track)
    check('generate_track chiede la coreografia a coreografia_del_brano',
          'coreografia_del_brano(' in sorgente_gt)
    check('e non ricostruisce le chiamate per conto suo',
          'build_choreography(' not in sorgente_gt
          and 'build_move_actions(' not in sorgente_gt)

    pagina = os.path.join(RADICE, 'web_migration_spike', 'genera_real', 'app.py')
    testo = open(pagina, encoding='utf-8').read()
    i = testo.index('def _actionlist_anteprima(')
    j = testo.index('\ndef ', i + 10)
    anteprima = testo[i:j]
    check('anche l\'anteprima passa da coreografia_del_brano',
          'coreografia_del_brano(' in anteprima)
    check('e nemmeno lei ricostruisce le chiamate',
          'build_choreography(' not in anteprima
          and 'build_move_actions(' not in anteprima)
    check('l\'anteprima non tiene piu\' un preset fisso',
          'DEFAULT_PRESET' not in anteprima)
    # solo il CODICE: la riga di commento che spiega il difetto corretto
    # contiene "170", e un controllo che si fa ingannare dalla propria
    # documentazione non serve a niente
    codice = '\n'.join(r for r in anteprima.splitlines()
                       if not r.strip().startswith('#'))
    check('ne\' un ripiego del gap scritto a mano', '170' not in codice)

    print('\n--- il preset scelto arriva al file ---')
    check('l\'elenco passato alla generazione porta il preset',
          "'preset': _preset_scelto(key)" in testo)
    check('e l\'analisi gia\' calcolata', "'analysis': analysis," in testo)
    check('generate_songs inoltra l\'analisi',
          "analysis=item.get('analysis')" in inspect.getsource(gen.generate_songs))
    check('generate_track sa riusarla invece di rifarla',
          'analysis' in inspect.signature(gen.generate_track).parameters)

    print('\n--- a parita\' di ingredienti, stessi colpi ---')
    an = analisi_finta()
    for preset in ('light', 'medium', 'high'):
        a = gen.coreografia_del_brano(an, preset=preset)
        b = gen.coreografia_del_brano(an, preset=preset)
        check('preset %s: due chiamate danno la stessa coreografia (%d colpi)'
              % (preset, len(a)), istanti(a) == istanti(b))

    print('\n--- e preset diversi danno coreografie diverse ---')
    # se fossero uguali vorrebbe dire che il cursore non conta nulla, che e'
    # esattamente il difetto da cui nasce questo file
    leggero = gen.coreografia_del_brano(an, preset='light')
    intenso = gen.coreografia_del_brano(an, preset='high')
    check('Leggero e Intenso non producono lo stesso risultato',
          istanti(leggero) != istanti(intenso),
          'leggero %d colpi, intenso %d' % (len(leggero), len(intenso)))

    print('\n--- coi marker, stessa cosa ---')
    marker = [10.0, 11.0, 12.0, 13.5, 15.0]
    m1 = gen.coreografia_del_brano(an, marker_times=marker, preset='medium',
                                   min_gap_ms=170)
    m2 = gen.coreografia_del_brano(an, marker_times=marker, preset='medium',
                                   min_gap_ms=170)
    check('due chiamate coi marker danno la stessa coreografia (%d colpi)'
          % len(m1), istanti(m1) == istanti(m2))

    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
