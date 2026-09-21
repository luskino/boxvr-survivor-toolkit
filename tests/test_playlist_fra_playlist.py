"""Copiare e spostare un brano da una playlist a un'altra.

Gira su cartelle temporanee, non tocca MAI la libreria vera del gioco -
stesso principio di test_playlist_manager.py.

Le cose che contano davvero e che qui si verificano:
  - la COREOGRAFIA segue il brano (e' il motivo per cui si sposta un brano
    invece di toglierlo e riaggiungerlo altrove);
  - la copia e' una copia VERA, non lo stesso oggetto condiviso;
  - le durate delle due playlist si ricalcolano tutte e due;
  - se la destinazione non e' scrivibile, la sorgente resta intatta - il
    caso in cui uno spostamento potrebbe far sparire una coreografia.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import boxvr_playlist_manager as pm

ok = fail = 0


def check(desc, cond):
    global ok, fail
    if cond:
        ok += 1
        print("  OK   %s" % desc)
    else:
        fail += 1
        print("  FAIL %s" % desc)


def make_trackdata(td_dir, tid, durata):
    with open(os.path.join(td_dir, tid + '.trackdata.txt'), 'w',
              encoding='utf-8') as f:
        json.dump({'originalTrackName': tid, 'originalArtist': 'x',
                   'duration': durata}, f)


def coreografia(n):
    """Una coreografia riconoscibile, per ritrovarla dall'altra parte."""
    return {'actionList': [{'musicActionType': 0,
                            'musicActionJSON': '{"marca": %d}' % n}]}


def make_playlist(path, nome, tracce):
    data = {
        'definition': {'workoutName': nome, 'game': 0, 'workoutStyle': 0,
                       'authorName': 'author', 'trackGenre': 0,
                       'leaderboardId': 'undefined', 'sonyLeaderboardId': -1,
                       'workoutId': '', 'hasSquats': False, 'hasJumps': False,
                       'workoutType': 1, 'duration': 0.0},
        'songs': [{'trackDataName': tid,
                   'serialisedActionList': coreografia(i)}
                  for i, tid in enumerate(tracce)],
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    return data


def leggi(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        td = os.path.join(tmp, 'TrackData')
        pl = os.path.join(tmp, 'WorkoutPlaylists')
        os.makedirs(td)
        os.makedirs(pl)
        for tid, d in (('aaa', 100.0), ('bbb', 200.0), ('ccc', 50.0)):
            make_trackdata(td, tid, d)

        a = os.path.join(pl, 'A' + pm.PLAYLIST_SUFFIX)
        b = os.path.join(pl, 'B' + pm.PLAYLIST_SUFFIX)

        print('\n--- spostare ---')
        make_playlist(a, 'A', ['aaa', 'bbb'])
        make_playlist(b, 'B', ['ccc'])
        marca_attesa = leggi(a)['songs'][1]['serialisedActionList']

        pm.move_song_to_playlist(a, 1, b, trackdata_dir=td)
        da, db = leggi(a), leggi(b)
        check('il brano se n\'e\' andato dalla sorgente',
              [s['trackDataName'] for s in da['songs']] == ['aaa'])
        check('ed e\' arrivato in fondo alla destinazione',
              [s['trackDataName'] for s in db['songs']] == ['ccc', 'bbb'])
        check('la coreografia lo ha seguito',
              db['songs'][1]['serialisedActionList'] == marca_attesa)
        check('la durata della sorgente e\' ricalcolata (100)',
              da['definition']['duration'] == 100.0)
        check('la durata della destinazione e\' ricalcolata (250)',
              db['definition']['duration'] == 250.0)

        print('\n--- copiare ---')
        make_playlist(a, 'A', ['aaa', 'bbb'])
        make_playlist(b, 'B', ['ccc'])
        pm.copy_song_to_playlist(a, 0, b, trackdata_dir=td)
        da, db = leggi(a), leggi(b)
        check('la sorgente conserva il brano',
              [s['trackDataName'] for s in da['songs']] == ['aaa', 'bbb'])
        check('la destinazione lo ha ricevuto',
              [s['trackDataName'] for s in db['songs']] == ['ccc', 'aaa'])
        check('la durata della destinazione e\' 150',
              db['definition']['duration'] == 150.0)

        print('\n--- la copia e\' indipendente ---')
        src, dst = pm.copy_song_to_playlist(a, 0, b, trackdata_dir=td)
        dst['songs'][-1]['serialisedActionList']['actionList'].append({'x': 1})
        check('toccare la copia non tocca l\'originale',
              src['songs'][0]['serialisedActionList']['actionList'] !=
              dst['songs'][-1]['serialisedActionList']['actionList'])

        print('\n--- posizione scelta ---')
        make_playlist(a, 'A', ['aaa'])
        make_playlist(b, 'B', ['bbb', 'ccc'])
        pm.copy_song_to_playlist(a, 0, b, trackdata_dir=td, position=0)
        check('infilato dove chiesto',
              [s['trackDataName'] for s in leggi(b)['songs']] ==
              ['aaa', 'bbb', 'ccc'])

        print('\n--- i rifiuti ---')
        try:
            pm.move_song_to_playlist(a, 0, a, trackdata_dir=td)
            check('rifiuta sorgente == destinazione', False)
        except ValueError:
            check('rifiuta sorgente == destinazione', True)
        try:
            pm.move_song_to_playlist(a, 9, b, trackdata_dir=td)
            check('rifiuta un indice fuori range', False)
        except IndexError:
            check('rifiuta un indice fuori range', True)
        try:
            pm.move_song_to_playlist(a, 0, os.path.join(pl, 'niente.txt'),
                                     trackdata_dir=td)
            check('rifiuta una destinazione inesistente', False)
        except ValueError:
            check('rifiuta una destinazione inesistente', True)

        print('\n--- se la destinazione non si scrive, la sorgente resta ---')
        make_playlist(a, 'A', ['aaa', 'bbb'])
        make_playlist(b, 'B', ['ccc'])
        prima = leggi(a)
        vero_save = pm.save_playlist

        def save_rotto(path, data, backup=True):
            if os.path.abspath(path) == os.path.abspath(b):
                raise OSError('disco pieno, per finta')
            return vero_save(path, data, backup)

        pm.save_playlist = save_rotto
        try:
            pm.move_song_to_playlist(a, 1, b, trackdata_dir=td)
        except OSError:
            pass
        finally:
            pm.save_playlist = vero_save
        check('la sorgente non ha perso niente', leggi(a) == prima)

        print('\n--- piu\' brani in un colpo solo ---')
        make_playlist(a, 'A', ['aaa', 'bbb', 'ccc'])
        make_playlist(b, 'B', [])
        pm.move_songs_to_playlist(a, [0, 2], b, trackdata_dir=td)
        da, db = leggi(a), leggi(b)
        check('dalla sorgente restano solo i non selezionati',
              [s['trackDataName'] for s in da['songs']] == ['bbb'])
        check('la destinazione li riceve nell\'ordine di partenza',
              [s['trackDataName'] for s in db['songs']] == ['aaa', 'ccc'])
        check('durata sorgente 200', da['definition']['duration'] == 200.0)
        check('durata destinazione 150', db['definition']['duration'] == 150.0)

        print('\n--- gli indici si tolgono dal fondo, non dall\'inizio ---')
        # togliendo 0 e poi 1, il secondo 1 punterebbe a un brano diverso:
        # e' l'errore che questo caso sorveglia
        make_playlist(a, 'A', ['aaa', 'bbb', 'ccc'])
        make_playlist(b, 'B', [])
        pm.move_songs_to_playlist(a, [0, 1], b, trackdata_dir=td)
        check('resta esattamente il terzo',
              [s['trackDataName'] for s in leggi(a)['songs']] == ['ccc'])

        print('\n--- indici sporchi ---')
        make_playlist(a, 'A', ['aaa', 'bbb'])
        make_playlist(b, 'B', [])
        pm.copy_songs_to_playlist(a, [1, 1, 0], b, trackdata_dir=td)
        check('i doppioni non duplicano e l\'ordine e\' quello della playlist',
              [s['trackDataName'] for s in leggi(b)['songs']] == ['aaa', 'bbb'])
        try:
            pm.copy_songs_to_playlist(a, [], b, trackdata_dir=td)
            check('rifiuta una selezione vuota', False)
        except ValueError:
            check('rifiuta una selezione vuota', True)
        prima_b = leggi(b)
        try:
            pm.copy_songs_to_playlist(a, [0, 99], b, trackdata_dir=td)
            check('un indice sbagliato blocca TUTTA l\'operazione', False)
        except IndexError:
            check('un indice sbagliato blocca TUTTA l\'operazione',
                  leggi(b) == prima_b)

        print('\n--- i fatti di ogni brano ---')
        f = pm.track_facts('aaa', trackdata_dir=td)
        check('un trackdata senza struttura non e\' analizzabile',
              f['analizzabile'] is False and f['punch_pct'] is None)
        with open(os.path.join(td, 'ddd.trackdata.txt'), 'w',
                  encoding='utf-8') as fh:
            json.dump({'originalTrackName': 'd', 'originalArtist': 'x',
                       'duration': 100.0, 'bpm': 128.0,
                       'beatStrucureJSON': json.dumps({'_segmentList': {
                           '_segments': [{'_length': 25.0, '_energyLevel': 2},
                                         {'_length': 25.0, '_energyLevel': 3},
                                         {'_length': 50.0, '_energyLevel': 0}]}})},
                      fh)
        f = pm.track_facts('ddd', trackdata_dir=td)
        check('il BPM arriva dal trackdata', f['bpm'] == 128.0)
        check('la percentuale di colpi conta pugni+misto sul totale (50%)',
              f['punch_pct'] == 50)

        print('\n--- il backup che l\'interfaccia prometteva ---')
        make_playlist(a, 'A', ['aaa', 'bbb'])
        pm.save_playlist(a, {'definition': {}, 'songs': []})
        bak = os.path.join(pl, pm.BACKUP_DIRNAME,
                           os.path.basename(a) + '.bak')
        check('la copia di sicurezza esiste', os.path.isfile(bak))
        check('e contiene la versione PRECEDENTE',
              len(leggi(bak)['songs']) == 2)

    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
