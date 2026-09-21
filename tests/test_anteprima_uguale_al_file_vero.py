"""La prova vera: si genera un brano e si confronta col suo anteprima.

`test_anteprima_uguale_al_file.py` controlla la STRUTTURA (una sola
funzione decide, preset e analisi viaggiano). Questo invece fa il giro
completo su un brano reale: calcola l'anteprima come la calcola la pagina,
poi chiama `generate_track` come la chiama la generazione, e pretende che
la lista di azioni scritta nel file sia la STESSA, colpo per colpo.

E' la differenza fra "il codice e' fatto bene" e "il risultato coincide".
Serve un audio vero: senza, il controllo lo dice e si ferma invece di
dichiararsi superato.
"""
import glob
import json
import os
import shutil
import sys
import tempfile

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
sys.path.insert(0, RADICE)

import boxvr_generator as gen          # noqa: E402

ok = fail = 0

# il cursore di intensita', uguale per i due lati del confronto
RATIO = 0.35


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


def trova_audio():
    for pat in ('**/*.mp3', '**/*.wav'):
        for p in sorted(glob.glob(os.path.join(RADICE, pat), recursive=True)):
            if os.path.getsize(p) > 1_000_000 and 'dist' not in p.lower():
                return p
    return None


def colpi(action_list):
    """Solo i MoveCue, ridotti a cio' che conta: quando, cosa, dove.

    `serialize_actions` ritorna {'actionList': [...]}, non la lista nuda.
    """
    if isinstance(action_list, dict):
        action_list = action_list.get('actionList') or []
    fuori = []
    for a in action_list:
        pl = json.loads(a['musicActionJSON'])
        if pl.get('musicActiontype') != 0:
            continue
        mv = pl.get('moveAction') or {}
        fuori.append((round(float(pl['startTime']), 4),
                      mv.get('moveType'), mv.get('moveChannel')))
    fuori.sort()
    return fuori


def main():
    audio = trova_audio()
    if not audio:
        print('  SALTATO: nessun audio di prova nel progetto')
        print('\n0 ok, 0 fail')
        return 0
    print('brano: %s\n' % os.path.basename(audio))

    for preset in ('light', 'high'):
        print('--- preset %s ---' % preset)
        # 1. l'anteprima, come la fa la pagina: analisi in cache +
        #    coreografia_del_brano
        res = gen.analyze_for_generate(audio)
        analisi = res['analysis']
        # gli STESSI ingredienti che passa la pagina: preset e cursore.
        # Il cursore decide i livelli di energia, e i livelli decidono la
        # coreografia - ometterlo qui vorrebbe dire confrontare due cose
        # diverse e chiamarlo difetto.
        azioni_anteprima = gen.coreografia_del_brano(
            analisi, preset=preset, punch_ratio=RATIO)

        # 2. il file vero, come lo fa la generazione - con la STESSA analisi
        out = tempfile.mkdtemp(prefix='boxvr_prova_')
        try:
            r = gen.generate_track(audio, out, preset=preset, analysis=analisi,
                                   punch_ratio=RATIO,
                                   beat_engine=res['engine_used'],
                                   log=lambda *_a, **_k: None)
            scritti = colpi(r['action_list'])
        finally:
            shutil.rmtree(out, ignore_errors=True)

        # l'anteprima passa da serialize_actions come il file, quindi si
        # confronta la stessa forma
        import boxvr_choreo as _c
        visti = colpi(_c.serialize_actions(azioni_anteprima, 'x',
                                           analisi['bpm'], 'x.wav'))

        check('stesso numero di colpi (anteprima %d, file %d)'
              % (len(visti), len(scritti)), len(visti) == len(scritti))
        check('stessi istanti, stessi tipi, stesse corsie',
              visti == scritti,
              'primi diversi: %s' % str([(a, b) for a, b in
                                         zip(visti, scritti) if a != b][:3])
              if visti != scritti else '')
        print()

    print('%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
