# -*- coding: utf-8 -*-
# BoxVR Survivor Toolkit - Copyright (C) 2026 Luca Giuseppe Buttacavoli
#
# Questo programma e' software libero: puoi ridistribuirlo e/o modificarlo
# secondo i termini della GNU General Public License come pubblicata dalla
# Free Software Foundation, versione 3 o (a tua scelta) successiva.
#
# E' distribuito nella speranza che sia utile, ma SENZA ALCUNA GARANZIA;
# senza neppure la garanzia implicita di COMMERCIABILITA' o IDONEITA' PER UNO
# SCOPO PARTICOLARE. Vedi la GNU General Public License per i dettagli.
#
# Dovresti aver ricevuto una copia della licenza insieme a questo programma
# (file LICENSE). Altrimenti: <https://www.gnu.org/licenses/>.

"""Una traccia per scoprire cosa fa il gioco con le combinazioni mai usate.

PERCHE'. `moveType` x `moveChannel` fa 36 combinazioni e i workout ufficiali
ne usano dodici. Le altre sono valori legali che il gioco deserializzerebbe
senza protestare, e nessuno sa cosa producano a schermo. Non si deduce
leggendo il codice: si scrive un file e si guarda.

La domanda piu' importante e' una sola. Ogni bersaglio porta un campo `hand`,
e il tipo `Hand` ha quattro valori: Left, Right, None e **Both**. Se `hand`
viene derivato da `moveChannel` - Front a sinistra, Back a destra - allora un
colpo in **Center** deve diventare `None` oppure `Both`. Se fosse `Both`,
avremmo il colpo ambidestro senza toccare una riga del gioco.

COME E' FATTA. Nove casi, uno alla volta, ben distanziati. Prima di ognuno
arriva un numero di diretti normali PARI AL NUMERO DEL CASO: uno prima del
caso 1, due prima del caso 2, e cosi' via. Cosi' si sa sempre dove si e'
senza guardare un orologio, e si ha un colpo noto con cui confrontare quello
che arriva dopo.

Ogni caso viene ripetuto OTTO volte di fila, a un colpo e mezzo l'uno: una
comparsa strana puo' essere un inciampo, otto no - e soprattutto danno il
tempo di provarci sopra invece di guardare e basta. Il caso del Jab in Center
ne ha dodici, perche' li' servono due prove distinte: una con la sinistra e
una con la destra.

NON BASTANO I COLPI. Provata in VR l'08/09 la sonda e' uscita muta e vuota.
Il motivo, letto poi in una playlist che funziona: ogni brano porta anche due
voci che non sono colpi - una col BPM (`musicActionType` 2) e una col brano da
suonare (tipo 3, con `wavFilePath` e `trackId`). Senza quelle il gioco non ha
niente da mettere in riproduzione, e senza musica non parte nemmeno la
coreografia. Le scrive `_voci_di_testa`, prese dal trackdata gia' installato.

NON TOCCA NIENTE. Scrive una playlist nuova in una cartella a scelta. Non
modifica trackdata, wav, ne' le playlist esistenti. Il brano su cui si appoggia
e' uno gia' installato, e viene solo NOMINATO.

    python sonda_combinazioni.py                 # elenca i brani disponibili
    python sonda_combinazioni.py <track_id>      # scrive la sonda
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

LOW = os.path.join(os.environ.get('USERPROFILE', ''), 'AppData', 'LocalLow',
                   'FITXR', 'BoxVR', 'Playlists')
TRACKDATA = os.path.join(LOW, 'TrackData')
TRACKDEFS = os.path.join(LOW, 'TrackDefinitions')

# I quattro generi di voce di una playlist. Solo il primo e' un colpo.
ACT_MOVE, ACT_MESSAGE, ACT_BPM, ACT_AUDIO = 0, 1, 2, 3

# I nomi, come li chiama il gioco
BLOCK, JAB, HOOK, UPPERCUT, DODGE, SQUAT = 100, 101, 102, 103, 104, 105
REST, STANCE = 1, 2
FRONT, FRONT_LOW, CENTER, CENTER_LOW, BACK, BACK_LOW = 0, 1, 2, 3, 4, 5

CANALE = {0: 'Front', 1: 'Front_Low', 2: 'Center', 3: 'Center_Low',
          4: 'Back', 5: 'Back_Low'}
TIPO = {100: 'Block', 101: 'Jab', 102: 'Hook', 103: 'UpperCut',
        104: 'Dodge', 105: 'Squat', 1: 'Rest', 2: 'StanceChange'}

# I nove casi, nell'ordine in cui arrivano. La domanda che ognuno pone e'
# scritta accanto: serve a chi guarda in VR, che deve sapere cosa cercare.
CASI = [
    (JAB, CENTER,
     'Compare un bersaglio? Se si, con quale mano lo prendi? Provalo con la '
     'sinistra E con la destra: se le accetta entrambe, e\' AMBIDESTRO.'),
    (JAB, FRONT_LOW,
     'Un diretto basso a sinistra: c\'e\'? E\' piu\' in basso di un diretto '
     'normale?'),
    (JAB, BACK_LOW,
     'Lo stesso a destra.'),
    (BLOCK, FRONT,
     'Uno scudo spostato a sinistra invece che al centro: si vede? Si para?'),
    (BLOCK, BACK,
     'Lo stesso a destra.'),
    (BLOCK, FRONT_LOW,
     'Scudo basso a sinistra: bisogna abbassarsi per pararlo?'),
    (BLOCK, BACK_LOW,
     'Lo stesso a destra.'),
]

# Rest e StanceChange sono usciti dalla sonda l'08/09, e non perche' non
# funzionino: `StanceChange` il gioco lo usa gia' per conto suo fra un brano
# e l'altro di una playlist. Metterlo in mezzo a un brano vorrebbe dire
# provare a mano una cosa che il gioco fa da se', col rischio di confondere i
# due usi. Restano mappati e intatti.

# I tempi, in secondi. Generosi di proposito: qui non conta la densita', conta
# poter dire con certezza CHE COSA si sta guardando.
INIZIO = 8.0           # il gioco parte, ci si mette in posizione
PASSO_CONTO = 0.9      # fra un diretto di conteggio e l'altro
DOPO_CONTO = 2.5       # silenzio fra il conteggio e il caso
PASSO_CASO = 1.6       # fra una ripetizione e l'altra del caso
DOPO_CASO = 4.0        # silenzio prima del prossimo conteggio

# Quante volte si ripete ogni caso. Otto e non tre: con tre si fa in tempo a
# guardare, non a PROVARE - e quello che serve sapere (si colpisce? con quale
# mano?) si scopre colpendo. Il primo caso ne ha dodici perche' vanno provate
# due mani, sei tentativi ciascuna.
RIPETIZIONI = 8
RIPETIZIONI_SPECIALI = {0: 12}   # indice del caso -> quante volte


def azione(t, move_type, canale):
    """Una voce della lista, nel formato che il gioco legge."""
    return {
        'musicActionType': ACT_MOVE,
        'musicActionJSON': json.dumps({
            'startTime': round(t, 4),
            'beatNumber': -1.0,
            'musicActiontype': ACT_MOVE,
            'moveAction': {'moveType': move_type, 'moveChannel': canale,
                           'sequenceBeat': 0, 'actionOffset': 0.0},
        }),
    }


def _wav_del_brano(tid, trackdata):
    """Il wav che il gioco deve suonare.

    Il trackdata porta il percorso con cui il brano e' stato generato, ed e'
    quello che usano le playlist funzionanti. Se quel file non c'e' piu' -
    cartella spostata, tool reinstallato - resta la copia che il gioco tiene
    accanto al trackdata, che c'e' sempre.
    """
    dichiarato = trackdata.get('originalFilePath') or ''
    if dichiarato and os.path.exists(dichiarato):
        return dichiarato
    accanto = os.path.join(TRACKDATA, tid + '.wav')
    return accanto.replace('\\', '/') if os.path.exists(accanto) else dichiarato


def _voci_di_testa(tid, trackdata):
    """Il BPM e il brano: le due voci che non sono colpi.

    Vanno in cima e a tempo zero, com'e' nelle playlist del gioco.
    """
    def voce(tipo, extra):
        corpo = {'startTime': 0.0, 'beatNumber': 0.0, 'musicActiontype': tipo}
        corpo.update(extra)
        return {'musicActionType': tipo, 'musicActionJSON': json.dumps(corpo)}

    return [
        voce(ACT_BPM, {'segmentBPM': float(trackdata.get('bpm') or 0.0)}),
        voce(ACT_AUDIO, {'wavFilePath': _wav_del_brano(tid, trackdata),
                         'trackId': tid}),
    ]


def _scendere(durata, t):
    """Il tempo come lo mostra il visore: quanto manca alla fine."""
    resta = max(0, int(round(durata - t)))
    return '%d:%02d' % (resta // 60, resta % 60)


def brani_installati():
    fuori = []
    if not os.path.isdir(TRACKDATA):
        return fuori
    for f in sorted(os.listdir(TRACKDATA)):
        if not f.endswith('.trackdata.txt'):
            continue
        tid = f.split('.')[0]
        try:
            d = json.load(io.open(os.path.join(TRACKDATA, f), encoding='utf-8'))
        except Exception:                      # noqa: BLE001
            continue
        fuori.append({
            'id': tid,
            'nome': '%s - %s' % (d.get('originalArtist', ''),
                                 d.get('originalTrackName', '')),
            'durata': d.get('duration') or 0.0,
            'bpm': d.get('bpm') or 0.0,
            'trackdata': d,
        })
    return fuori


def costruisci(track_id):
    azioni = []
    piano = []
    t = INIZIO
    for n, (mt, ch, domanda) in enumerate(CASI, start=1):
        # il conteggio: n diretti normali, che si sanno riconoscere
        t_conto = t
        for i in range(n):
            azioni.append(azione(t, JAB, FRONT if i % 2 == 0 else BACK))
            t += PASSO_CONTO
        t += DOPO_CONTO
        # e il caso vero, tre volte
        t_caso = t
        quante = RIPETIZIONI_SPECIALI.get(n - 1, RIPETIZIONI)
        for _ in range(quante):
            azioni.append(azione(t, mt, ch))
            t += PASSO_CASO
        piano.append({'n': n, 'tipo': TIPO.get(mt, mt), 'canale': CANALE.get(ch, ch),
                      'conto_a': round(t_conto, 1), 'caso_a': round(t_caso, 1),
                      'quante': quante, 'domanda': domanda})
        t += DOPO_CASO
    return azioni, piano, t


def main():
    brani = brani_installati()
    if len(sys.argv) < 2:
        if not brani:
            raise SystemExit('Nessun brano installato trovato in %s' % TRACKDATA)
        print('Brani installati (serve uno lungo almeno %d secondi):\n'
              % int(costruisci('x')[2]))
        for b in brani:
            print('  %s  %6.0fs  %5.0f bpm  %s'
                  % (b['id'], b['durata'], b['bpm'], b['nome'][:44]))
        print('\nRilancia con:  python sonda_combinazioni.py <track_id>')
        return

    tid = sys.argv[1]
    scelto = next((b for b in brani if b['id'] == tid), None)
    if scelto is None:
        raise SystemExit('Il brano %s non risulta installato.' % tid)

    azioni, piano, durata = costruisci(tid)
    if durata > scelto['durata']:
        raise SystemExit('La sonda dura %.0fs ma il brano solo %.0fs: '
                         'scegline uno piu\' lungo.' % (durata, scelto['durata']))

    testa = _voci_di_testa(tid, scelto['trackdata'])
    wav = json.loads(testa[1]['musicActionJSON'])['wavFilePath']
    if not wav or not os.path.exists(wav):
        raise SystemExit('Non trovo il wav del brano (%s): senza quello la '
                         'playlist resta muta.' % (wav or 'nessun percorso'))

    playlist = {
        'definition': {
            'workoutName': 'ZZ Sonda combinazioni',
            'game': 0, 'workoutStyle': 0, 'authorName': 'toolkit',
            'trackGenre': 0, 'leaderboardId': 'undefined',
            'sonyLeaderboardId': -1, 'workoutId': '',
            'hasSquats': False, 'hasJumps': False, 'workoutType': 1,
            'duration': scelto['durata'],
        },
        'songs': [{'trackDataName': tid,
                   'serialisedActionList': {'actionList': testa + azioni}}],
    }

    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sonda')
    os.makedirs(dest, exist_ok=True)
    fp = os.path.join(dest, 'ZZ Sonda combinazioni.workoutplaylist.txt')
    with io.open(fp, 'w', encoding='utf-8') as f:
        json.dump(playlist, f)

    # Niente foglio .md: quello che serve sapere si stampa qui e si legge in
    # chat, senza un file da aprire mentre si ha il visore in mano.

    print('Sonda scritta in: %s' % dest)
    print('  %d colpi + 2 voci di testa (bpm e brano), %d casi, dura %.0fs '
          'su %.0fs disponibili'
          % (len(azioni), len(piano), durata, scelto['durata']))
    print('  brano: %s' % scelto['nome'])
    print('  audio: %s' % wav)
    print('\nORDINE DEI CASI (il conteggio dice dove sei):')
    for p in piano:
        print('   %d diretti -> %-12s in %-10s  a %5.0fs  x%d'
              % (p['n'], p['tipo'], p['canale'], p['caso_a'], p['quante']))
    print('\nPer provarla va copiata in:')
    print('   %s' % os.path.join(LOW, 'WorkoutPlaylists', 'BoxVR'))
    print('Non l\'ho copiata: la libreria del gioco non si tocca senza un si\' esplicito.')


if __name__ == '__main__':
    main()
