"""Le tre manopole nuove del pannello avanzate fanno quello che dicono?

  - `colpi_al_minuto_forzati`  vince sui tre preset
  - `serie_di_diretti_massima` limita la lunghezza delle serie
  - `respiro_dentro_la_serie_ms` decide il passo DENTRO la serie

Gira su un brano sintetico costruito qui: niente libreria vera, niente
dipendenza da quali brani ha installato chi esegue i test.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import boxvr_choreo as c          # noqa: E402
import tuning                     # noqa: E402

ok = fail = 0


def check(desc, cond):
    global ok, fail
    if cond:
        ok += 1
        print('  OK   %s' % desc)
    else:
        fail += 1
        print('  FAIL %s' % desc)


def beats_finti(n=480, bpm=120.0):
    """Una griglia regolare: 120 bpm, mezzo secondo a beat."""
    passo = 60.0 / bpm
    return [{'_triggerTime': i * passo, '_beatInBar': (i % 4) + 1,
             '_index': i, '_bpm': bpm} for i in range(n)]


APO = chr(39)


def rng_fisso():
    """Un generatore con seme fisso: la finestra veloce e' probabilistica,
    e senza seme il controllo passerebbe o no a seconda del sorteggio."""
    import random
    return random.Random('tetto-serie')


def serie_piu_lunga(azioni):
    """Quanti colpi ha la piu' lunga serie di diretti prodotta.

    Una serie e' un gruppo di colpi consecutivi marcati '_figure' =
    'arm_combo': e' il tag che lascia _jab_combo, quindi non si confonde
    con colpi che per caso capitano vicini.
    """
    piu = corrente = 0
    for a in sorted(azioni, key=lambda x: x['startTime']):
        if a.get('_figure') == 'arm_combo':
            corrente += 1
            piu = max(piu, corrente)
        else:
            corrente = 0
    return piu


def main():
    beats = beats_finti()
    durata = beats[-1]['_triggerTime']

    print('\n--- il tetto sulla lunghezza della serie ---')
    # Una finestra veloce lunga dieci secondi: senza tetto produce una
    # serie lunga quanto la finestra. E' il caso che la manopola deve
    # governare. Si guarda cosa esce, non dove sta il taglio.
    eventi = [{'type': 'fast', 'start': 10.0, 'end': 20.0}]
    for tetto in (2, 3, 6):
        tuning.azzera_dal_vivo()
        tuning.imposta_dal_vivo({'serie_di_diretti_massima': tetto})
        c.rileggi_tuning()
        uscite = c._apply_rhythm_events([], eventi, beats, preset='high',
                                        rng=rng_fisso())
        piu = serie_piu_lunga(uscite)
        check('col tetto a %d la serie piu%s lunga che esce e%s %d'
              % (tetto, APO, APO, piu), 0 < piu <= tetto)

    print('\n--- il passo dentro la serie ---')
    tuning.azzera_dal_vivo()
    tuning.imposta_dal_vivo({'serie_di_diretti_massima': 5})
    c.rileggi_tuning()
    serie = c._jab_combo(beats, 10.0, 5)
    passi = [round(b['startTime'] - a['startTime'], 4)
             for a, b in zip(serie, serie[1:])]
    check('a zero la serie resta a un beat (0.5s): %s' % passi,
          passi and all(abs(p - 0.5) < 1e-6 for p in passi))

    tuning.imposta_dal_vivo({'respiro_dentro_la_serie_ms': 180})
    c.rileggi_tuning()
    serie = c._jab_combo(beats, 10.0, 5)
    passi = [round(b['startTime'] - a['startTime'], 4)
             for a, b in zip(serie, serie[1:])]
    check('a 180 ms la serie corre a 0.18s: %s' % passi,
          passi and all(abs(p - 0.18) < 1e-6 for p in passi))
    check('i colpi della serie sono tutti marcati con lo stesso identificativo',
          len({a.get('_serie') for a in serie}) == 1
          and serie[0].get('_serie') is not None)

    print('\n--- il passo stretto sopravvive al controllo di giocabilita\' ---')
    # senza la deroga, enforce_playability diraderebbe la serie: e' proprio
    # il difetto che la deroga esiste per evitare
    dopo = c.enforce_playability(list(serie), beats)
    check('la serie a 180 ms resta intera (%d colpi su %d)'
          % (len(dopo), len(serie)), len(dopo) == len(serie))

    print('\n--- due serie diverse NON si scambiano la deroga ---')
    a = c._jab_combo(beats, 10.0, 3)
    b = c._jab_combo(beats, 10.0 + 0.18, 3)      # accavallata apposta
    check('sono due serie con identificativi diversi',
          a[0].get('_serie') != b[0].get('_serie'))
    check('la deroga non vale fra serie diverse',
          not c._stessa_serie(a, b))

    print('\n--- la densita\' imposta ---')
    tuning.azzera_dal_vivo(); c.rileggi_tuning()
    finte = [{'startTime': float(i), 'beatNumber': float(i),
              'moveType': c.MOVE_JAB,
              'moveChannel': c.CH_FRONT if i % 2 == 0 else c.CH_BACK}
             for i in range(int(durata))]
    partenza = len(finte) * 60.0 / durata
    for voluti in (30, 60):
        out = c.porta_ai_colpi_al_minuto(list(finte), beats, voluti,
                                         durata_s=durata)
        d = len(out) * 60.0 / durata
        check('da %.0f a %d colpi/min -> %.1f' % (partenza, voluti, d),
              abs(d - voluti) <= max(2.0, voluti * 0.05))

    print('\n--- i marker dell\'utente non si toccano mai ---')
    miei = [dict(x, _sidecar=True) for x in finte[:20]]
    misto = miei + [x for x in finte[20:]]
    out = c.porta_ai_colpi_al_minuto(misto, beats, 20, durata_s=durata)
    check('tutti i %d marker sono ancora li\'' % len(miei),
          sum(1 for a in out if a.get('_sidecar')) == len(miei))

    print('\n--- a zero non fa niente ---')
    prima = list(finte)
    out = c.porta_ai_colpi_al_minuto(prima, beats, 0, durata_s=durata)
    check('con la manopola a zero la coreografia non cambia',
          len(out) == len(prima))

    tuning.azzera_dal_vivo(); c.rileggi_tuning()
    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
