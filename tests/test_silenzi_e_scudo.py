"""Le tre manopole del 21 settembre.

  - `silenzio_massimo_battute`      quanto a lungo il brano puo' tacere
  - `silenzi_ammessi`               quante di quelle pause restano
  - `respiro_fra_scudo_e_pugno_ms`  il pavimento in tempo reale fra scudo
                                    e pugno, che la regola in battute non
                                    puo' esprimere

Gira su griglie sintetiche costruite qui: niente libreria vera, niente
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
    passo = 60.0 / bpm
    return [{'_triggerTime': i * passo, '_beatInBar': (i % 4) + 1,
             '_index': i, '_bpm': bpm} for i in range(n)]


def jab(t, canale=0):
    return {'startTime': float(t), 'beatNumber': float(t) * 2.0,
            'moveType': c.MOVE_JAB, 'moveChannel': canale}


def buchi_in_battute(azioni, beats):
    """I vuoti fra colpi consecutivi, contati in battute della griglia."""
    ts = [b['_triggerTime'] for b in beats]
    az = sorted(azioni, key=lambda a: a['startTime'])
    return [c._battute_fra(ts, a['startTime'], b['startTime'])
            for a, b in zip(az, az[1:])]


def main():
    beats = beats_finti()          # 120 bpm, mezzo secondo a beat

    print('\n--- il tetto sulla lunghezza di un silenzio ---')
    # Quattro colpi all'inizio, poi il vuoto per quaranta battute, poi
    # altri quattro: e' la forma che il difetto ha nei brani veri, dove un
    # segmento a energia zero non produce niente.
    base = [jab(i * 0.5) for i in range(4)] + [jab(20.0 + i * 0.5) for i in range(4)]
    for tetto in (4, 8, 16):
        uscite = c.riempi_i_silenzi(list(base), beats, tetto,
                                    silenzi_ammessi=0)
        peggio = max(buchi_in_battute(uscite, beats))
        check('col tetto a %2d battute il vuoto piu%s lungo che resta e%s %d'
              % (tetto, chr(39), chr(39), peggio), peggio <= tetto)

    print('\n--- quanti silenzi sopravvivono ---')
    # Tre buchi lunghi, distinti e distanti.
    tre = ([jab(i * 0.5) for i in range(4)]
           + [jab(20.0 + i * 0.5) for i in range(4)]
           + [jab(40.0 + i * 0.5) for i in range(4)]
           + [jab(60.0 + i * 0.5) for i in range(4)])
    for ammessi in (0, 1, 2):
        uscite = c.riempi_i_silenzi(list(tre), beats, 8,
                                    silenzi_ammessi=ammessi)
        rimasti = sum(1 for g in buchi_in_battute(uscite, beats) if g > 8)
        check('con %d ammessi ne restano %d' % (ammessi, rimasti),
              rimasti == ammessi)

    print('\n--- la manopola spenta non tocca niente ---')
    uscite = c.riempi_i_silenzi(list(base), beats, 0)
    check('a zero la coreografia esce identica',
          [a['startTime'] for a in uscite] == [a['startTime'] for a in base])

    print('\n--- il pavimento fra scudo e pugno ---')
    tuning.azzera_dal_vivo()
    c.rileggi_tuning()
    scudo = {'moveType': c.MOVE_BLOCK, 'moveChannel': c.CH_CENTER}
    diretto = {'moveType': c.MOVE_JAB, 'moveChannel': c.CH_FRONT}
    # 175.78 bpm e' il brano segnalato (Kanine - Light It Up): mezzo beat
    # sono 165 ms, e in VR lo scudo che diventa diretto a quella distanza
    # non si fa.
    veloce = 60.0 / 175.78
    lento = 60.0 / 90.0
    chiesto_ms = c._required_gap_beats(scudo, diretto, veloce) * veloce * 1000
    check('a 176 bpm chiede %d ms invece dei 165 di mezzo beat' % round(chiesto_ms),
          round(chiesto_ms) >= 275)
    check('a 90 bpm comanda ancora la regola in battute (mezzo beat = 333 ms)',
          c._required_gap_beats(scudo, diretto, lento) == c._regola_in_battute(scudo, diretto))
    check('senza beat_len il comportamento e%s quello di prima' % chr(39),
          c._required_gap_beats(scudo, diretto) == c._regola_in_battute(scudo, diretto))
    check('scudo verso scudo non e%s toccato' % chr(39),
          c._required_gap_beats(scudo, scudo, veloce)
          == c._regola_in_battute(scudo, scudo))
    check('due diretti a lati alternati restano a mezzo beat',
          c._required_gap_beats(diretto, {'moveType': c.MOVE_JAB,
                                          'moveChannel': c.CH_BACK}, veloce) == 0.5)

    print('\n--- e si vede sulla coreografia, non solo sulla regola ---')
    veloci = beats_finti(n=400, bpm=175.78)
    passo = 60.0 / 175.78
    coppia = [{'startTime': 10.0, 'beatNumber': 0.0,
               'moveType': c.MOVE_BLOCK, 'moveChannel': c.CH_CENTER},
              {'startTime': 10.0 + passo / 2.0, 'beatNumber': 0.0,
               'moveType': c.MOVE_JAB, 'moveChannel': c.CH_FRONT}]
    def distanza_ms(azioni):
        """Quanto restano lontani, in ms. None se uno dei due e' caduto.

        Il controllo di giocabilita' preferisce ALLONTANARE invece di
        scartare, quando c'e' spazio: e' il comportamento giusto, e questo
        controllo misura l'esito, non la strada scelta per arrivarci.
        """
        az = sorted(azioni, key=lambda a: a['startTime'])
        return None if len(az) < 2 else (az[1]['startTime'] - az[0]['startTime']) * 1000

    d = distanza_ms(c.enforce_playability([dict(a) for a in coppia], veloci))
    check('scudo e diretto finiscono ad almeno 280 ms (o uno dei due cade): %s'
          % ('caduto' if d is None else '%d ms' % round(d)),
          d is None or d >= 279.9)

    tuning.azzera_dal_vivo()
    tuning.imposta_dal_vivo({'respiro_fra_scudo_e_pugno_ms': 0})
    c.rileggi_tuning()
    d = distanza_ms(c.enforce_playability([dict(a) for a in coppia], veloci))
    check('con la manopola a zero il mezzo beat torna ammesso: %s'
          % ('caduto' if d is None else '%d ms' % round(d)),
          d is not None and d < 200)
    tuning.azzera_dal_vivo()
    c.rileggi_tuning()

    print('\n--- i colpi fra due squat vanno in basso ---')
    fra_squat = [
        {'startTime': 1.0, 'moveType': c.MOVE_SQUAT, 'moveChannel': c.CH_CENTER},
        {'startTime': 1.5, 'moveType': c.MOVE_JAB, 'moveChannel': c.CH_FRONT},
        {'startTime': 2.0, 'moveType': c.MOVE_SQUAT, 'moveChannel': c.CH_CENTER},
        {'startTime': 4.0, 'moveType': c.MOVE_SQUAT, 'moveChannel': c.CH_CENTER},
        {'startTime': 4.0, 'moveType': c.MOVE_HOOK, 'moveChannel': c.CH_FRONT},
        # squat lontanissimi ai due lati: di accosciato non c'e' niente, e
        # senza la finestra di tempo questo colpo veniva abbassato lo stesso
        {'startTime': 20.0, 'moveType': c.MOVE_JAB, 'moveChannel': c.CH_BACK},
        {'startTime': 40.0, 'moveType': c.MOVE_SQUAT, 'moveChannel': c.CH_CENTER},
        {'startTime': 41.0, 'moveType': c.MOVE_JAB, 'moveChannel': c.CH_FRONT},
    ]
    uscite = c.abbassa_i_colpi_fra_squat([dict(a) for a in fra_squat])
    per_tempo = {round(a['startTime'], 2): a for a in uscite
                 if a['moveType'] != c.MOVE_SQUAT}
    check('il diretto fra due squat passa in corsia bassa',
          per_tempo[1.5]['moveChannel'] == c.CH_FRONT_LOW)
    check('il gancio simultaneo a uno squat pure',
          per_tempo[4.0]['moveChannel'] == c.CH_FRONT_LOW)
    check('con gli squat a venti secondi il colpo resta alto',
          per_tempo[20.0]['moveChannel'] == c.CH_BACK)
    check('un diretto con uno squat solo prima resta alto',
          per_tempo[41.0]['moveChannel'] == c.CH_FRONT)

    print('\n--- due scudi non si nascondono a vicenda ---')
    scudi = [{'startTime': t, 'moveType': c.MOVE_BLOCK,
              'moveChannel': c.CH_CENTER} for t in (1.0, 1.5, 4.0, 4.4, 9.0)]
    tenuti = [a['startTime']
              for a in c.dirada_gli_scudi_sovrapposti([dict(a) for a in scudi])]
    check('a due secondi di distanza minima restano %s' % tenuti,
          tenuti == [1.0, 4.0, 9.0])
    check('a zero non si tocca niente',
          len(c.dirada_gli_scudi_sovrapposti([dict(a) for a in scudi], 0)) == 5)
    # lo scudo in combo con uno squat e' una figura sola: fra due vicini
    # sopravvive quello, non il primo arrivato
    combo = [{'startTime': 1.0, 'moveType': c.MOVE_BLOCK, 'moveChannel': c.CH_CENTER},
             {'startTime': 1.5, 'moveType': c.MOVE_BLOCK, 'moveChannel': c.CH_CENTER_LOW},
             {'startTime': 1.5, 'moveType': c.MOVE_SQUAT, 'moveChannel': c.CH_CENTER}]
    tenuti = sorted(a['startTime'] for a in c.dirada_gli_scudi_sovrapposti(
        [dict(a) for a in combo]) if a['moveType'] == c.MOVE_BLOCK)
    check('fra i due sopravvive quello in combo con lo squat', tenuti == [1.5])

    print('\n--- le manopole sono nel pannello ---')
    dentro = [k for g in tuning.GRUPPI for k in g[2]]
    for chiave in ('silenzio_massimo_battute', 'silenzi_ammessi',
                   'respiro_fra_scudo_e_pugno_ms',
                   'distanza_minima_fra_scudi_s'):
        check('%s compare in un gruppo' % chiave, chiave in dentro)

    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
