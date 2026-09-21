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

"""La prova figure corta: due colpi per figura, di fila.

COME SI LEGGE. Le figure vanno a coppie e ogni figura da verificare arriva
subito dopo una gia' in uso che le somiglia. Il confronto e' immediato
proprio perche' i due sono attaccati.

LA FIRMA. Non c'e' una sezione di riconoscimento a parte: la firma e' la
struttura stessa, due colpi *sullo stesso lato* di fila per ogni coppia. Il
generatore del gioco alterna, e i jab che si e' inventato quando la lista non
gli andava bene erano sparsi.

QUELLO CHE HA DETTO IL PRIMO GIRO (21 settembre). Diretti alti e bassi
identici in tutte e due le versioni: il canale Low esiste nel codice ma non
si vede addosso. Le schivate Center e Back sono finite su lati diversi -
quella si e' rivelata utile. E i montanti **non sono comparsi affatto**,
nemmeno quelli alti, che tutti i workout veri usano a centinaia: quindi non
era una risposta sui montanti bassi, era la sonda rotta.

L'UNICA DIFFERENZA fra la sonda e un workout vero era `beatNumber`, scritto
a -1 su ogni colpo invece del numero di battuta. Il commento nel generatore
dice che e' "quello che il gioco usa per sincronizzare". I jab reggevano lo
stesso, i montanti a quanto pare no. Questo giro lo scrive giusto: se i
montanti alti tornano, era quello, e la domanda sui bassi si puo' finalmente
fare.

    python coreografia_prova_breve.py                 # elenca i brani
    python coreografia_prova_breve.py <track_id>      # scrive la coreografia
"""
import io
import json
import math
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

LOW = os.path.join(os.environ.get('USERPROFILE', ''), 'AppData', 'LocalLow',
                   'FITXR', 'BoxVR', 'Playlists')
TRACKDATA = os.path.join(LOW, 'TrackData')

ACT_MOVE, ACT_BPM, ACT_AUDIO = 0, 2, 3

BLOCK, JAB, HOOK, UPPERCUT, DODGE, SQUAT = 100, 101, 102, 103, 104, 105
FRONT, FRONT_LOW, CENTER, CENTER_LOW, BACK, BACK_LOW = 0, 1, 2, 3, 4, 5

# Quanto stanno larghi i due colpi della stessa coppia, e quanto una coppia
# dalla successiva. Il primo numero non e' prudenza a caso: nei workout veri
# due colpi uguali sullo stesso braccio arrivano fino a 0,52 s per gancio e
# montante e 0,16 s per il jab, quindi 0,70 s e' comodo per tutti. Non e' la
# spaziatura ad aver fatto sparire i montanti al primo giro.
DENTRO_LA_COPPIA_S = 0.70
FRA_LE_COPPIE_S = 1.60
PARTENZA_S = 6.0

# L'ordine conta: ogni figura da verificare arriva subito dopo la gemella
# gia' in uso, cosi' la differenza (o l'assenza di differenza) si vede senza
# doversi ricordare niente.
FIGURE = [
    ('Diretto sinistro',       JAB,      FRONT,     'controllo: al primo giro e\' arrivato'),
    ('Montante sinistro ALTO', UPPERCUT, FRONT,     'CONTROLLO CHIAVE: al primo giro mancava'),
    ('Montante sinistro BASSO', UPPERCUT, FRONT_LOW, 'mai usato'),
    ('Montante destro ALTO',   UPPERCUT, BACK,      'controllo'),
    ('Montante destro BASSO',  UPPERCUT, BACK_LOW,  'mai usato'),
    ('Gancio sinistro ALTO',   HOOK,     FRONT,     'controllo'),
    ('Gancio sinistro BASSO',  HOOK,     FRONT_LOW, 'gia\' nei workout veri, mai guardato'),
    ('Gancio destro ALTO',     HOOK,     BACK,      'controllo'),
    ('Gancio destro BASSO',    HOOK,     BACK_LOW,  'gia\' nei workout veri, mai guardato'),
    ('Schivata CENTER',        DODGE,    CENTER,    'quale lato? va detto quale arriva PRIMA'),
    ('Schivata BACK',          DODGE,    BACK,      'l\'altro lato'),
]


def azione(t, numero_battuta, mossa, canale):
    """Un colpo. `numero_battuta` non e' decorazione.

    Al primo giro qui c'era -1 su ogni colpo, com'e' in tutte le sonde
    precedenti, e i montanti non sono mai comparsi. In un workout vero questo
    campo porta il numero di battuta calcolato sulla griglia, ed e' quello con
    cui il gioco sincronizza.
    """
    return {
        'musicActionType': ACT_MOVE,
        'musicActionJSON': json.dumps({
            'startTime': round(t, 4),
            'beatNumber': round(float(numero_battuta), 4),
            'musicActiontype': ACT_MOVE,
            'moveAction': {'moveType': mossa, 'moveChannel': canale,
                           'sequenceBeat': 0, 'actionOffset': 0.0},
        }),
    }


def voci_di_testa(tid, td):
    """Le due voci senza cui la playlist e' muta - e muta non prova niente.

    E' l'errore che aveva reso inutile la primissima sonda: la lista di mosse
    c'era, l'audio no, e il gioco davanti a un brano senza traccia si
    comportava in modo tutto suo.
    """
    def voce(tipo, extra):
        corpo = {'startTime': 0.0, 'beatNumber': 0.0, 'musicActiontype': tipo}
        corpo.update(extra)
        return {'musicActionType': tipo, 'musicActionJSON': json.dumps(corpo)}

    dichiarato = td.get('originalFilePath') or ''
    if not (dichiarato and os.path.exists(dichiarato)):
        accanto = os.path.join(TRACKDATA, tid + '.wav')
        if os.path.exists(accanto):
            dichiarato = accanto.replace('\\', '/')
    return [
        voce(ACT_BPM, {'segmentBPM': float(td.get('bpm') or 0.0)}),
        voce(ACT_AUDIO, {'wavFilePath': dichiarato, 'trackId': tid}),
    ], dichiarato


def beats_di(td):
    b = json.loads(td['beatStrucureJSON'])
    return [x['_triggerTime'] for x in b['_beatList']['_beats']]


def _passo(beats, secondi):
    """Quanti beat servono per coprire almeno `secondi`.

    Si misura sulla griglia vera invece di fissare un numero: a 90 bpm due
    beat sono un secondo e a 160 ne sono tre quarti, e la coppia deve restare
    giocabile in tutti e due i casi.
    """
    if len(beats) < 3:
        return 2
    campione = beats[:41]
    passi = [b - a for a, b in zip(campione, campione[1:])]
    medio = sum(passi) / len(passi) if passi else 0.5
    return max(1, int(math.ceil(secondi / medio))) if medio > 0 else 2


def costruisci(beats):
    dentro = _passo(beats, DENTRO_LA_COPPIA_S)
    fra = _passo(beats, FRA_LE_COPPIE_S)

    i = next((k for k, t in enumerate(beats) if t >= PARTENZA_S), 0)
    azioni, piano = [], []
    for titolo, mossa, canale, nota in FIGURE:
        if i + dentro >= len(beats):
            break
        # il numero di battuta e' l'indice del beat: qui ogni colpo cade
        # esattamente su un beat della griglia, quindi non serve la frazione
        # che invece serve al generatore vero quando aggancia gli onset
        azioni.append(azione(beats[i], i, mossa, canale))
        azioni.append(azione(beats[i + dentro], i + dentro, mossa, canale))
        piano.append({'titolo': titolo, 'nota': nota,
                      'da': beats[i], 'a': beats[i + dentro]})
        i += dentro + fra
    return azioni, piano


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


def mmss(t):
    return '%d:%02d' % (int(t) // 60, int(t) % 60)


def main():
    tutti = brani()
    if len(sys.argv) < 2:
        if not tutti:
            raise SystemExit('Nessun brano installato in %s' % TRACKDATA)
        print('Brani installati (ne bastano 60 secondi):\n')
        for b in tutti:
            print('  %s  %6.0fs  %s' % (b['id'], b['durata'], b['nome'][:46]))
        print('\nRilancia con:  python coreografia_prova_breve.py <track_id>')
        return

    tid = sys.argv[1]
    b = next((x for x in tutti if x['id'] == tid), None)
    if b is None:
        raise SystemExit('Il brano %s non risulta installato.' % tid)

    beats = beats_di(b['td'])
    azioni, piano = costruisci(beats)
    testa, wav = voci_di_testa(tid, b['td'])
    if not wav or not os.path.exists(wav):
        raise SystemExit('Non trovo il wav del brano: la playlist sarebbe muta.')

    playlist = {
        'definition': {
            'workoutName': 'ZZ Prova figure breve 2',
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
    fp = os.path.join(dest, 'ZZ Prova figure breve 2.workoutplaylist.txt')
    with io.open(fp, 'w', encoding='utf-8') as f:
        json.dump(playlist, f)

    print('Scritta in: %s' % dest)
    print('  %d colpi (%d figure x 2) + 2 voci di testa'
          % (len(azioni), len(piano)))
    print('  brano: %s' % b['nome'])
    print('  dura da %s a %s\n' % (mmss(piano[0]['da']), mmss(piano[-1]['a'])))
    print('ORDINE DEI COLPI:')
    for n, p in enumerate(piano, 1):
        print('  %2d. %-24s x2   %s - %s   (%s)'
              % (n, p['titolo'], mmss(p['da']), mmss(p['a']), p['nota']))
    print('\nPer provarla va copiata in:')
    print('   %s' % os.path.join(LOW, 'WorkoutPlaylists', 'BoxVR'))


if __name__ == '__main__':
    main()
