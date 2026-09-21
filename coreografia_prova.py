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

"""Una coreografia di prova per le quattro figure mai usate.

COSA SI STA PROVANDO. Leggendo l'IL del gioco (`PopulateCacheCR`) risultano
diciassette figure pre-costruite, e le nostre coreografie ne usano undici.
Quattro delle avanzate sono interessanti: **diretto basso** e **montante
basso**, su tutti e due i lati. Che esistano nel codice e' certo; che il gioco
le disegni dove ci si aspetta non lo e', e non lo decide un file - lo decide
il visore.

LA FIRMA IN TESTA. La prima domanda non e' "come sono i colpi bassi", e'
"sta suonando il nostro file?". C'e' il sospetto che il gioco, davanti a una
lista che non gli va bene, se ne faccia una sua: dei jab sporadici che non
abbiamo scritto noi. Per questo i primi venti secondi sono una figura che
nessun generatore produrrebbe mai - otto diretti sinistri di fila, tutti sul
battere, poi otto destri. Se quella non arriva, tutto il resto non si
interpreta nemmeno.

COM'E' COSTRUITA. Sulla griglia vera del brano: ogni colpo cade su un beat
del trackdata, non su un tempo inventato. Le sezioni si annunciano da sole
perche' fra una e l'altra c'e' silenzio.

    python coreografia_prova.py                 # elenca i brani
    python coreografia_prova.py <track_id>      # scrive la coreografia
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

LOW = os.path.join(os.environ.get('USERPROFILE', ''), 'AppData', 'LocalLow',
                   'FITXR', 'BoxVR', 'Playlists')
TRACKDATA = os.path.join(LOW, 'TrackData')

ACT_MOVE, ACT_BPM, ACT_AUDIO = 0, 2, 3

BLOCK, JAB, HOOK, UPPERCUT, DODGE, SQUAT = 100, 101, 102, 103, 104, 105
FRONT, FRONT_LOW, CENTER, CENTER_LOW, BACK, BACK_LOW = 0, 1, 2, 3, 4, 5

MOSSA = {100: 'Block', 101: 'Jab', 102: 'Hook', 103: 'UpperCut',
         104: 'Dodge', 105: 'Squat'}
CANALE = {0: 'Front', 1: 'Front_Low', 2: 'Center', 3: 'Center_Low',
          4: 'Back', 5: 'Back_Low'}

# Lo stesso lato non regge due colpi troppo vicini: e' il vincolo che il
# generatore vero chiama MIN_GAP_ARM. Qui si tiene largo, perche' la prova
# non e' sulla densita'.
GAP_STESSO_LATO = 0.55          # secondi
GAP_MINIMO = 0.28               # fra due colpi qualunque


def lato(canale):
    """Front e Front_Low sono lo stesso braccio; Back e Back_Low pure."""
    return canale // 2


# ------------------------------------------------------------- le sezioni
# (titolo, da che secondo, quanti beat saltare fra un colpo e l'altro,
#  la figura da ripetere, cosa guardare)
SEZIONI = [
    # tre beat e non due: otto colpi di fila sullo stesso braccio a 0,68s
    # l'uno sono giocabili ma stancano, e questa sezione serve a riconoscere,
    # non a far sudare
    ('Firma di riconoscimento', 8.0, 3,
     [(JAB, FRONT)] * 8 + [(JAB, BACK)] * 8,
     'Otto diretti sinistri di fila, poi otto destri, tutti regolari. '
     'Nessun generatore scrive una cosa cosi\': se arriva, sta suonando il '
     'nostro file. Se NON arriva, fermati qui e dimmelo.'),

    ('Riferimento: come si sente il normale', 34.0, 2,
     [(JAB, FRONT), (JAB, BACK), (HOOK, FRONT), (JAB, BACK),
      (JAB, FRONT), (UPPERCUT, BACK), (JAB, FRONT), (JAB, BACK)],
     'Roba gia' + ' vista, serve solo come metro di paragone per le due '
     'sezioni dopo.'),

    ('DIRETTI BASSI', 58.0, 2,
     [(JAB, FRONT), (JAB, FRONT_LOW), (JAB, BACK), (JAB, BACK_LOW),
      (JAB, FRONT_LOW), (JAB, BACK_LOW), (JAB, FRONT_LOW), (JAB, BACK_LOW)],
     'Alto e basso alternati, cosi\' la differenza si vede. Arrivano tutti? '
     'I bassi stanno piu\' in basso davvero, o sono alla stessa altezza? '
     'Si colpiscono comodi o bisogna piegarsi troppo?'),

    ('MONTANTI BASSI', 88.0, 3,
     [(UPPERCUT, FRONT), (UPPERCUT, FRONT_LOW), (UPPERCUT, BACK),
      (UPPERCUT, BACK_LOW), (UPPERCUT, FRONT_LOW), (UPPERCUT, BACK_LOW)],
     'Stessa idea sui montanti. Attenzione se il montante basso ha senso '
     'come gesto: e\' quello che rischia di piu\' di risultare strano.'),

    ('SCHIVATA A DESTRA', 118.0, 4,
     [(DODGE, CENTER), (DODGE, BACK), (DODGE, CENTER), (DODGE, BACK)],
     'Oggi tutte le schivate le scriviamo in Center, e il gioco le manda '
     'tutte sullo stesso lato. Qui si alternano Center e Back: sono due '
     'schivate diverse o sono identiche?'),
]


def azione(t, mossa, canale):
    return {
        'musicActionType': ACT_MOVE,
        'musicActionJSON': json.dumps({
            'startTime': round(t, 4),
            'beatNumber': -1.0,
            'musicActiontype': ACT_MOVE,
            'moveAction': {'moveType': mossa, 'moveChannel': canale,
                           'sequenceBeat': 0, 'actionOffset': 0.0},
        }),
    }


def voci_di_testa(tid, td):
    def voce(tipo, extra):
        corpo = {'startTime': 0.0, 'beatNumber': 0.0, 'musicActiontype': tipo}
        corpo.update(extra)
        return {'musicActionType': tipo, 'musicActionJSON': json.dumps(corpo)}

    dichiarato = td.get('originalFilePath') or ''
    if not (dichiarato and os.path.exists(dichiarato)):
        accanto = os.path.join(TRACKDATA, tid + '.wav')
        dichiarato = accanto.replace('\\', '/') if os.path.exists(accanto) else dichiarato
    return [
        voce(ACT_BPM, {'segmentBPM': float(td.get('bpm') or 0.0)}),
        voce(ACT_AUDIO, {'wavFilePath': dichiarato, 'trackId': tid}),
    ], dichiarato


def beats_di(td):
    b = json.loads(td['beatStrucureJSON'])
    return [x['_triggerTime'] for x in b['_beatList']['_beats']]


def costruisci(beats):
    """Mette ogni figura sul primo beat utile, saltando quelli occupati."""
    azioni, piano, scartati = [], [], 0
    ultimo_per_lato = {}
    ultimo = -99.0

    for titolo, da, passo, figura, domanda in SEZIONI:
        # il primo beat da cui partire
        i = next((k for k, t in enumerate(beats) if t >= da), None)
        if i is None:
            continue
        inizio = None
        messi = 0
        for n, (mossa, canale) in enumerate(figura):
            k = i + n * passo
            if k >= len(beats):
                break
            t = beats[k]
            l = lato(canale)
            if t - ultimo < GAP_MINIMO or t - ultimo_per_lato.get(l, -99.0) < GAP_STESSO_LATO:
                scartati += 1
                continue
            azioni.append(azione(t, mossa, canale))
            ultimo_per_lato[l] = t
            ultimo = t
            messi += 1
            if inizio is None:
                inizio = t
        piano.append({'titolo': titolo, 'da': inizio if inizio is not None else da,
                      'a': ultimo, 'quanti': messi, 'domanda': domanda,
                      'figura': figura})
    return azioni, piano, scartati


def brani():
    fuori = []
    for f in sorted(os.listdir(TRACKDATA)):
        if not f.endswith('.trackdata.txt'):
            continue
        try:
            d = json.load(io.open(os.path.join(TRACKDATA, f), encoding='utf-8'))
        except Exception:                      # noqa: BLE001
            continue
        fuori.append({'id': f.split('.')[0], 'td': d,
                      'nome': '%s - %s' % (d.get('originalArtist', ''),
                                           d.get('originalTrackName', '')),
                      'durata': d.get('duration') or 0.0})
    return fuori


def scendere(durata, t):
    r = max(0, int(round(durata - t)))
    return '%d:%02d' % (r // 60, r % 60)


def main():
    tutti = brani()
    if len(sys.argv) < 2:
        if not tutti:
            raise SystemExit('Nessun brano installato in %s' % TRACKDATA)
        print('Brani installati (serve almeno 150 secondi):\n')
        for b in tutti:
            print('  %s  %6.0fs  %s' % (b['id'], b['durata'], b['nome'][:46]))
        print('\nRilancia con:  python coreografia_prova.py <track_id>')
        return

    tid = sys.argv[1]
    b = next((x for x in tutti if x['id'] == tid), None)
    if b is None:
        raise SystemExit('Il brano %s non risulta installato.' % tid)

    beats = beats_di(b['td'])
    azioni, piano, scartati = costruisci(beats)
    testa, wav = voci_di_testa(tid, b['td'])
    if not wav or not os.path.exists(wav):
        raise SystemExit('Non trovo il wav del brano: la playlist sarebbe muta.')

    playlist = {
        'definition': {
            'workoutName': 'ZZ Prova figure nuove',
            'game': 0, 'workoutStyle': 0, 'authorName': 'toolkit',
            'trackGenre': 0, 'leaderboardId': 'undefined',
            'sonyLeaderboardId': -1, 'workoutId': '',
            'hasSquats': False, 'hasJumps': False, 'workoutType': 1,
            'duration': b['durata'],
        },
        'songs': [{'trackDataName': tid,
                   'serialisedActionList': {'actionList': testa + azioni}}],
    }

    dest = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sonda')
    os.makedirs(dest, exist_ok=True)
    fp = os.path.join(dest, 'ZZ Prova figure nuove.workoutplaylist.txt')
    with io.open(fp, 'w', encoding='utf-8') as f:
        json.dump(playlist, f)

    # Niente foglio da aprire a parte: quello che c'e' da guardare si legge
    # qui sotto e finisce in chat. Un file .md in piu' e' una cosa in piu' da
    # cercare mentre si ha il visore in mano.
    print('Scritta in: %s' % dest)
    print('  %d colpi + 2 voci di testa, %d scartati per spaziatura'
          % (len(azioni), scartati))
    print('  brano: %s' % b['nome'])
    print('  audio: %s\n' % wav)
    print('COSA CONTROLLARE:')
    for p in piano:
        print('\n  %s  -  countdown %s  (%d colpi)'
              % (p['titolo'], scendere(b['durata'], p['da']), p['quanti']))
        print('     %s' % p['domanda'])
    print('\nPer provarla va copiata in:')
    print('   %s' % os.path.join(LOW, 'WorkoutPlaylists', 'BoxVR'))
    print('Non l\'ho copiata: la libreria del gioco non si tocca senza un si\'.')


if __name__ == '__main__':
    main()
