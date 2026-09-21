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

"""Aggiungere colpi al repertorio del gioco.

COS'E' LA MAPPA. BoxVR decide quale bersaglio far comparire cercando la
coppia (mano, mossa) in una tabella - `MoveActionToCueMap`, che si chiama
"BasicCues" e vive in `sharedassets1.assets`. Se la coppia non c'e', non esce
niente: e' per questo che un Jab in corsia centrale spariva senza dire
niente, provato in VR l'08/09.

Le dodici voci di fabbrica:

    Both   Block          Left/Right  Dodge
    Both   Squat          Left/Right  Hook
    Both   Rest           Left/Right  UpperCut
    Both   StanceChange   Left/Right  Jab

`Hand.Both` non e' teoria: quattro voci lo usano gia'.

PERCHE' AGGIUNGERE E NON REDIRIGERE. Cambiare la mano di una voce esistente
sarebbe quattro byte in-place, ma toglierebbe un colpo per darne un altro -
e due di quelle voci servono al gioco per conto suo: `StanceChange` compare
fra un brano e l'altro di una playlist. Aggiungere e' piu' lavoro ma non
porta via niente.

COSA COMPORTA. Una voce sono 20 byte, e l'oggetto ha solo 4 byte di padding
dopo di se': quindi il file va ricostruito. Si sposta tutto cio' che segue,
si aggiornano le posizioni nella tabella degli oggetti e la dimensione nel
suo header. Lo spostamento e' di 24 e non 20 byte per non rompere
l'allineamento a 8 che il formato usa fra un oggetto e l'altro.

E' l'operazione piu' invasiva che questo progetto fa su un file del gioco.
Per questo: backup prima, rilettura dopo, e un ripristino che rimette il file
originale.
"""
import os
import shutil
import struct
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
if QUI not in sys.path:
    sys.path.insert(0, QUI)

from assets_unity import FileAssets, Lettore          # noqa: E402

FILE_MAPPA = 'sharedassets1.assets'
CLASSE = 'MoveActionToCueMap'
GGM = 'globalgamemanagers.assets'
ALLINEA = 8

MANO = {0: 'Left', 1: 'Right', 2: 'None', 3: 'Both'}
MOSSA = {0: 'None', 1: 'Rest', 2: 'StanceChange', 100: 'Block', 101: 'Jab',
         102: 'Hook', 103: 'UpperCut', 104: 'Dodge', 105: 'Squat'}
LEFT, RIGHT, NONE, BOTH = 0, 1, 2, 3


def _percorso(game_dir, nome):
    return os.path.join(game_dir, 'BoxVR_Data', nome)


def _script_id(game_dir):
    g = FileAssets(_percorso(game_dir, GGM))
    for o in g.per_classe('MonoScript'):
        try:
            r = Lettore(g.dati(o), 0, g.little)
            r.stringa()
            r.i += 4 + 16
            if r.stringa() == CLASSE:
                return o['path_id']
        except Exception:                  # noqa: BLE001
            continue
    raise LookupError('%s non trovato fra gli script del gioco' % CLASSE)


def _trova(game_dir):
    """L'oggetto della mappa, cercato per classe e non per posizione."""
    sid = _script_id(game_dir)
    a = FileAssets(_percorso(game_dir, FILE_MAPPA))
    for o in a.per_classe('MonoBehaviour'):
        try:
            r = Lettore(a.dati(o), 0, a.little)
            r.i += 12
            r.byte()
            r.allinea()
            r.i += 4
            if r.i64() == sid:
                return a, o
        except Exception:                  # noqa: BLE001
            continue
    raise LookupError('nessun oggetto usa %s in %s' % (CLASSE, FILE_MAPPA))


def leggi(game_dir):
    """Le voci della mappa, con dove comincia ognuna."""
    a, o = _trova(game_dir)
    r = Lettore(a.dati(o), 0, a.little)
    r.i += 12
    r.byte()
    r.allinea()
    r.i += 12
    nome = r.stringa()
    gioco = r.i32()
    quante = r.i32()
    voci = []
    for _ in range(quante):
        rel = r.i
        mano = r.i32()
        mossa = r.i32()
        fid = r.i32()
        pid = r.i64()
        voci.append({'mano': mano, 'mossa': mossa, 'prefab_file': fid,
                     'prefab': pid, 'offset': o['inizio'] + rel,
                     'etichetta': '%s + %s' % (MANO.get(mano, mano),
                                               MOSSA.get(mossa, mossa))})
    return {'file': a.percorso, 'nome': nome, 'game': gioco,
            'voci': voci, 'oggetto': o, 'assets': a}


def prefab_di(stato, mano, mossa):
    """Il bersaglio usato da una coppia gia' mappata, per riusarlo."""
    for v in stato['voci']:
        if v['mano'] == mano and v['mossa'] == mossa:
            return v['prefab_file'], v['prefab']
    return None


# ------------------------------------------------------------- scrittura
def _backup(percorso):
    b = '%s.repertorio_backup_%s' % (percorso, time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(percorso, b)
    return b


def aggiungi(game_dir, nuove):
    """Aggiunge voci alla mappa. `nuove` = [(mano, mossa, prefab_file, prefab)].

    Il file viene ricostruito: i dati dell'oggetto crescono, tutto cio' che
    segue slitta, e la tabella degli oggetti viene riscritta con le posizioni
    nuove. Non si tocca la struttura dei metadati - i campi hanno dimensione
    fissa - quindi cambiano solo dei numeri, mai la forma del file.
    """
    if not nuove:
        return False, 'nessuna voce da aggiungere'
    stato = leggi(game_dir)
    a, o = stato['assets'], stato['oggetto']
    gia = {(v['mano'], v['mossa']) for v in stato['voci']}
    da_fare = [n for n in nuove if (n[0], n[1]) not in gia]
    if not da_fare:
        return False, 'quelle coppie ci sono gia\''

    raw = bytearray(a.raw)
    vecchia_lung = o['lunghezza']
    inizio = o['inizio']
    corpo = bytes(raw[inizio:inizio + vecchia_lung])

    # 1. il contenuto nuovo: si riscrive il conteggio e si appendono le voci
    #    in coda alla lista. La lista e' l'ultimo campo dell'oggetto, quindi
    #    "in coda alla lista" e "in coda all'oggetto" coincidono - se un
    #    giorno non fosse piu' vero, il controllo qui sotto se ne accorge.
    r = Lettore(corpo, 0, a.little)
    r.i += 12
    r.byte()
    r.allinea()
    r.i += 12
    r.stringa()
    r.i += 4                                # game
    pos_conteggio = r.i
    quante = r.i32()
    fine_lista = r.i + quante * 20
    if fine_lista != len(corpo):
        return False, ('la lista non finisce dove finisce l\'oggetto '
                       '(%d contro %d): non aggiungo niente'
                       % (fine_lista, len(corpo)))

    nuovo_corpo = bytearray(corpo)
    struct.pack_into('<i', nuovo_corpo, pos_conteggio, quante + len(da_fare))
    for mano, mossa, fid, pid in da_fare:
        nuovo_corpo += struct.pack('<iii q', mano, mossa, fid, pid)

    # Di quanto slitta chi viene dopo. Si misura fra i CONFINI, non dalla
    # crescita del corpo: l'oggetto vecchio finiva a 292 byte e il successivo
    # cominciava a 296, perche' il formato allinea a 8. Ricavare lo
    # slittamento dai 60 byte aggiunti dava 64 e lasciava un buco di 8 byte
    # che nel file di fabbrica non esiste - il difetto che ha reso muto e
    # vuoto il primo test in VR dell'08/09.
    def _al_confine(x):
        avanzo = (x - a.data_offset) % ALLINEA
        return x + ((ALLINEA - avanzo) % ALLINEA)

    dopo_prima = _al_confine(inizio + vecchia_lung)
    dopo_adesso = _al_confine(inizio + len(nuovo_corpo))
    slitta = dopo_adesso - dopo_prima
    if slitta % ALLINEA:
        return False, 'lo slittamento (%d) non e\' allineato: non tocco niente' % slitta

    # 2. il file nuovo: prima, l'oggetto cresciuto, il riempimento, il resto
    riempimento = b'\x00' * (dopo_adesso - (inizio + len(nuovo_corpo)))
    # si riparte dal confine, non dalla fine dell'oggetto: il riempimento
    # vecchio va buttato, non trascinato (sarebbe il buco, di nuovo)
    dopo = bytes(raw[dopo_prima:])
    nuovo = bytes(raw[:inizio]) + bytes(nuovo_corpo) + riempimento + dopo

    # 3. la tabella: dimensione di questo oggetto, posizione di quelli dopo
    nuovo = bytearray(nuovo)
    r2 = Lettore(bytes(nuovo), a.pos_oggetti, a.little)
    n = r2.i32()
    r2.allinea()
    for _ in range(n):
        pos_voce = r2.i
        path_id = r2.i64()
        b_start = r2.u32()
        r2.u32()
        r2.i32()
        assoluto = a.data_offset + b_start
        if path_id == o['path_id']:
            struct.pack_into('<I', nuovo, pos_voce + 12, len(nuovo_corpo))
        elif assoluto > inizio:
            struct.pack_into('<I', nuovo, pos_voce + 8, b_start + slitta)

    # 4. l'header: la dimensione del file (big endian, come tutto l'header)
    struct.pack_into('>I', nuovo, 4, len(nuovo))

    percorso = stato['file']
    backup = _backup(percorso)
    with open(percorso, 'wb') as f:
        f.write(bytes(nuovo))

    # 5. si rilegge: se la mappa non torna, si rimette il file di prima.
    #    Un asset rotto non da' errore alla scrittura, lo da' al gioco.
    try:
        controllo = leggi(game_dir)
        atteso = len(stato['voci']) + len(da_fare)
        if len(controllo['voci']) != atteso:
            raise ValueError('rilette %d voci invece di %d'
                             % (len(controllo['voci']), atteso))
        for mano, mossa, _f, _p in da_fare:
            if not any(v['mano'] == mano and v['mossa'] == mossa
                       for v in controllo['voci']):
                raise ValueError('la voce %s + %s non si rilegge'
                                 % (MANO.get(mano), MOSSA.get(mossa)))
    except Exception as e:                 # noqa: BLE001
        shutil.copy2(backup, percorso)
        return False, 'non riuscito (%s): file rimesso com\'era' % e

    return True, ('aggiunte %d voci (%s). Backup: %s'
                  % (len(da_fare),
                     ', '.join('%s+%s' % (MANO.get(m), MOSSA.get(a_))
                               for m, a_, _f, _p in da_fare),
                     os.path.basename(backup)))


def backup_disponibili(game_dir):
    p = _percorso(game_dir, FILE_MAPPA)
    d = os.path.dirname(p)
    base = os.path.basename(p) + '.repertorio_backup_'
    return sorted((f for f in os.listdir(d) if f.startswith(base)), reverse=True)


def ripristina(game_dir):
    """Rimette il file com'era prima della prima aggiunta."""
    b = backup_disponibili(game_dir)
    if not b:
        return False, 'nessun backup del repertorio'
    p = _percorso(game_dir, FILE_MAPPA)
    shutil.copy2(os.path.join(os.path.dirname(p), b[-1]), p)
    return True, 'repertorio rimesso com\'era (%s)' % b[-1]


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    game = sys.argv[1] if len(sys.argv) > 1 else r"E:\SteamLibrary\steamapps\common\BOXVR"
    s = leggi(game)
    print('%s  «%s»  %d voci' % (os.path.basename(s['file']), s['nome'], len(s['voci'])))
    for v in s['voci']:
        print('   %-22s prefab %-5d  offset %d' % (v['etichetta'], v['prefab'], v['offset']))


if __name__ == '__main__':
    main()
