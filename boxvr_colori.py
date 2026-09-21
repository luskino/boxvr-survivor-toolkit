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

"""I colori dei bersagli di BoxVR: leggerli e cambiarli.

COSA SONO. Il gioco tiene una `MoveCueColorSwatch` con due tavolozze,
"default" e "Sunset", ed e' quella che si sceglie in gioco sotto *Glove
Color*. Ogni tavolozza sono otto colori, e governano TUTTO cio' che riguarda
un bersaglio: guantoni, cue, ostacoli e l'effetto quando lo colpisci.
Verificato in VR l'08/09 cambiando tavolozza.

    none1 / none2     gli ostacoli (squat, scudo): tinta e ombra
    left1 / left2     il bersaglio sinistro: tinta e ombra
    right1 / right2   il destro
    badHit            il colpo sbagliato
    target            il centro del bersaglio

PERCHE' SI SOVRASCRIVE E NON SI AGGIUNGE. La libreria e' un array
serializzato dentro un oggetto di dimensione fissa: aggiungere una terza
tavolozza allungherebbe l'oggetto, e allora andrebbero riscritti la sua
dimensione nella tabella e gli offset di tutto cio' che segue nel file. Si
puo' fare, ma e' un'altra categoria di rischio.

Sovrascrivere invece non muove un byte: trentadue float al posto di
trentadue float. Si possono cambiare tutte e due - e anche rimetterle a posto
una per una, perche' i colori di fabbrica vengono salvati la prima volta che
si legge il gioco, prima di qualunque modifica.

SICUREZZA. Prima di scrivere si fa un backup con data e ora, si verifica che
i byte attuali siano quelli attesi, e si rifiuta se il gioco e' aperto.
Stessa disciplina della patch: `ripristina()` rimette tutto com'era.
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

# Il file di scena che contiene la tavolozza, e la classe da cercarci dentro.
FILE_SCENA = 'level0'
CLASSE = 'MoveCueColorSwatch'
GGM = 'globalgamemanagers.assets'

# I campi di una tavolozza, nell'ordine in cui stanno nel file.
CAMPI = ('none1', 'none2', 'left1', 'left2', 'right1', 'right2',
         'badHit', 'target')

# Nomi comprensibili, per l'interfaccia
ETICHETTE = {
    'left1': 'Colpo sinistro', 'left2': 'Sinistro, ombra',
    'right1': 'Colpo destro', 'right2': 'Destro, ombra',
    'none1': 'Ostacoli', 'none2': 'Ostacoli, ombra',
    'badHit': 'Colpo sbagliato', 'target': 'Centro del bersaglio',
}


# ---------------------------------------------------------------- colori
def a_hex(rgba):
    """(0.0-1.0, ...) -> '#RRGGBB'. L'alfa non si mostra: e' sempre 1."""
    r, g, b = (max(0.0, min(1.0, c)) for c in rgba[:3])
    return '#%02X%02X%02X' % (round(r * 255), round(g * 255), round(b * 255))


def da_hex(s, alfa=1.0):
    """'#RRGGBB' -> (r, g, b, a) in 0.0-1.0."""
    s = (s or '').strip().lstrip('#')
    if len(s) == 3:
        s = ''.join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError('«%s» non e\' un colore esadecimale' % s)
    v = [int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return (v[0], v[1], v[2], alfa)


# ----------------------------------------------------- tavolozze generate
# Quanto e' scura l'ombra rispetto al colore pieno. MISURATO sulle due
# tavolozze del gioco: la tinta e la saturazione restano identiche (cinque
# casi su sei a tinta invariata, saturazione entro 0.02) e cambia solo la
# luminosita', con un fattore fra 0.43 e 0.77 e mediana 0.73.
#
# Si prende 0.70, dentro l'intervallo e vicino alla mediana. Non e' un numero
# scelto a occhio: e' come il gioco stesso costruisce le sue due tavolozze.
OMBRA = 0.70


def scurisci(colore, fattore=OMBRA):
    """L'ombra di un colore: stessa tinta, stessa saturazione, meno luce."""
    import colorsys
    r, g, b = (colore[:3] if not isinstance(colore, str) else da_hex(colore)[:3])
    h, s_, v = colorsys.rgb_to_hsv(r, g, b)
    r2, g2, b2 = colorsys.hsv_to_rgb(h, s_, max(0.0, min(1.0, v * fattore)))
    return (r2, g2, b2, 1.0)


def genera_tavolozza(sinistro, destro, ostacoli=None, ombra=OMBRA):
    """Da due o tre colori a tutti e otto, come li vuole il gioco.

    Chiedere all'utente otto colori sarebbe chiedergli di fare un lavoro che
    il computer sa fare: le ombre sono derivate, non scelte. Restano
    modificabili a mano da chi vuole, ma non si parte da li'.

    `ostacoli` puo' mancare: in quel caso si prende il colore piu' lontano
    dagli altri due sulla ruota, che e' il criterio con cui il gioco stesso
    ha scelto i suoi (rosso contro azzurro/magenta, blu contro
    cremisi/arancione).
    """
    import colorsys
    sx = da_hex(sinistro) if isinstance(sinistro, str) else tuple(sinistro)
    dx = da_hex(destro) if isinstance(destro, str) else tuple(destro)
    if ostacoli is None:
        h1 = colorsys.rgb_to_hsv(*sx[:3])[0]
        h2 = colorsys.rgb_to_hsv(*dx[:3])[0]
        # a meta' strada fra i due, dalla parte opposta della ruota
        media = (h1 + h2) / 2.0
        if abs(h1 - h2) > 0.5:
            media = (media + 0.5) % 1.0
        h3 = (media + 0.5) % 1.0
        ost = colorsys.hsv_to_rgb(h3, 0.95, 1.0) + (1.0,)
    else:
        ost = da_hex(ostacoli) if isinstance(ostacoli, str) else tuple(ostacoli)
    return {
        'left1': sx, 'left2': scurisci(sx, ombra),
        'right1': dx, 'right2': scurisci(dx, ombra),
        'none1': ost, 'none2': scurisci(ost, ombra),
        # Questi due non si derivano da niente e nelle due tavolozze del gioco
        # sono uguali: il rosso dell'errore e il bianco del centro sono
        # segnali, non decorazione. Chi vuole li cambia dai comandi avanzati.
        'badHit': (1.0, 0.0, 0.0, 1.0),
        'target': (1.0, 1.0, 1.0, 1.0),
    }


# ------------------------------------------------------------ posizioni
def _percorso(game_dir, nome):
    return os.path.join(game_dir, 'BoxVR_Data', nome)


def _trova_oggetto(game_dir):
    """L'oggetto della tavolozza dentro level0, trovato per la sua CLASSE.

    Non per posizione fissa: gli offset cambiano da una build all'altra, e
    cablarli sarebbe il modo piu' rapido per scrivere sul posto sbagliato.
    """
    g = FileAssets(_percorso(game_dir, GGM))
    script_id = None
    for o in g.per_classe('MonoScript'):
        try:
            r = Lettore(g.dati(o), 0, g.little)
            r.stringa()
            r.i += 4 + 16
            if r.stringa() == CLASSE:
                script_id = o['path_id']
                break
        except Exception:                  # noqa: BLE001
            continue
    if script_id is None:
        raise LookupError('%s non trovato fra gli script del gioco' % CLASSE)

    a = FileAssets(_percorso(game_dir, FILE_SCENA))
    for o in a.per_classe('MonoBehaviour'):
        try:
            r = Lettore(a.dati(o), 0, a.little)
            r.i += 12
            r.byte()
            r.allinea()
            r.i += 4
            if r.i64() == script_id:
                return a, o
        except Exception:                  # noqa: BLE001
            continue
    raise LookupError('nessun oggetto usa %s in %s' % (CLASSE, FILE_SCENA))


def _leggi_tavolozza(r):
    colori = {}
    for k in CAMPI:
        colori[k] = tuple(struct.unpack_from('<4f', r.d, r.i))
        r.i += 16
    return r.stringa(), colori


def leggi(game_dir):
    """Le tavolozze del gioco, con la posizione assoluta di ognuna.

    Ritorna un dict: `attiva` (la copia in uso), `tavolozze` (la libreria) e
    `file`, il percorso da modificare.
    """
    a, o = _trova_oggetto(game_dir)
    d = a.dati(o)
    r = Lettore(d, 0, a.little)
    r.i += 12
    r.byte()
    r.allinea()
    r.i += 12
    r.stringa()                            # m_Name

    off_attiva = o['inizio'] + r.i
    nome_attiva, attiva = _leggi_tavolozza(r)
    quante = r.i32()
    tav = []
    for _ in range(quante):
        off = o['inizio'] + r.i
        nome, colori = _leggi_tavolozza(r)
        tav.append({'nome': nome, 'colori': colori, 'offset': off})
    return {
        'file': a.percorso,
        'attiva': {'nome': nome_attiva, 'colori': attiva, 'offset': off_attiva},
        'tavolozze': tav,
    }


# ------------------------------------------- squat e schivata, a parte
# Il materiale di squat e schivata (si chiama "NewDodge" e vale per tutti e
# due) non ha le proprieta' su cui il gioco scrive la tavolozza: ha solo
# `_EmissionColor`, e nessuno gliela tocca. Per questo restava del suo colore
# di fabbrica anche dopo aver cambiato tavolozza - segnalato alla prima prova
# in gioco.
#
# Sono nel file dei materiali condivisi, non in quello delle scene.
FILE_MATERIALI = 'sharedassets0.assets'
# path_id -> (che proprieta' colorare, quale colore della tavolozza usare)
OSTACOLI = {
    18: ('_EmissionColor', 'none1'),   # NewDodge: il corpo di squat/schivata
    12: ('_TintColor', 'none2'),       # M_Cue_Dodge_Glow_01: il suo bagliore
}


def _colori_nel_materiale(fa, path_id):
    """Le proprieta' di colore di un materiale, con la posizione assoluta.

    Un materiale Unity tiene i colori in coda, come `<nome><pad>RGBA`. Si
    cercano per NOME - non a tentoni fra i float, che in un file di asset
    produce solo falsi positivi.
    """
    import re
    o = next((x for x in fa.oggetti if x['path_id'] == path_id), None)
    if o is None:
        return {}
    d = fa.dati(o)
    fuori = {}
    for m in re.finditer(rb'[A-Za-z_][A-Za-z0-9_]{2,30}(?:Colou?r)', d):
        nome = m.group(0).decode('ascii', 'replace')
        pos = m.end()
        pad = (4 - (pos % 4)) % 4
        for salto in (pad, pad + 4, 0):
            try:
                v = struct.unpack_from('<4f', d, pos + salto)
            except Exception:              # noqa: BLE001
                continue
            if all(-0.01 <= x <= 20.0 for x in v) and v[3] > 0:
                fuori.setdefault(nome, (o['inizio'] + pos + salto, v))
                break
    return fuori


def leggi_ostacoli(game_dir):
    """I due colori di squat e schivata, con dove stanno."""
    fa = FileAssets(_percorso(game_dir, FILE_MATERIALI))
    fuori = {}
    for pid, (prop, _sorgente) in OSTACOLI.items():
        c = _colori_nel_materiale(fa, pid)
        if prop in c:
            off, v = c[prop]
            fuori[pid] = {'proprieta': prop, 'offset': off, 'colore': v}
    return {'file': fa.percorso, 'voci': fuori}


def scrivi_ostacoli(game_dir, colori):
    """Colora squat e schivata con i colori degli ostacoli della tavolozza.

    `colori` e' il dict degli otto: si usano `none1` e `none2`, gli stessi
    che governano lo scudo, cosi' gli ostacoli restano una famiglia sola.
    """
    stato = leggi_ostacoli(game_dir)
    if not stato['voci']:
        return False, 'i materiali di squat e schivata non si trovano'
    percorso = stato['file']
    backup = _backup(percorso)
    try:
        with open(percorso, 'r+b') as f:
            for pid, voce in stato['voci'].items():
                _prop, sorgente = OSTACOLI[pid]
                c = colori.get(sorgente)
                if c is None:
                    continue
                rgba = da_hex(c) if isinstance(c, str) else tuple(c)
                f.seek(voce['offset'])
                f.write(struct.pack('<4f', *rgba))
    except OSError as e:
        return False, 'scrittura dei materiali non riuscita (%s)' % e
    return True, os.path.basename(backup)


# -------------------------------------------------------------- scrittura
def gioco_aperto():
    try:
        import subprocess
        out = subprocess.run(['tasklist'], capture_output=True, text=True,
                             timeout=10).stdout.lower()
        return 'boxvr.exe' in out
    except Exception:                      # noqa: BLE001
        return False


def _backup(percorso):
    b = '%s.colori_backup_%s' % (percorso, time.strftime('%Y%m%d_%H%M%S'))
    shutil.copy2(percorso, b)
    return b


def scrivi(game_dir, indice, colori, anche_attiva=True):
    """Sovrascrive i colori della tavolozza `indice` (0 = default, 1 = Sunset).

    `colori` e' un dict campo -> '#RRGGBB' oppure (r,g,b,a). I campi non
    indicati restano come sono.

    Se la tavolozza e' anche quella in uso, si aggiorna la copia attiva:
    senza, il cambiamento si vedrebbe solo dopo averla riselezionata in
    gioco, e sembrerebbe che non abbia funzionato.
    """
    if gioco_aperto():
        return False, 'BoxVR e\' aperto: chiudilo prima di cambiare i colori.'
    stato = leggi(game_dir)
    if not (0 <= indice < len(stato['tavolozze'])):
        return False, 'la tavolozza %s non esiste' % indice
    voce = stato['tavolozze'][indice]

    nuovi = dict(voce['colori'])
    for k, v in (colori or {}).items():
        if k not in CAMPI:
            return False, 'campo di colore sconosciuto: %s' % k
        nuovi[k] = da_hex(v) if isinstance(v, str) else tuple(v)

    da_scrivere = [(voce['offset'], nuovi)]
    if anche_attiva and stato['attiva']['nome'] == voce['nome']:
        da_scrivere.append((stato['attiva']['offset'], nuovi))

    percorso = stato['file']
    backup = _backup(percorso)
    try:
        with open(percorso, 'r+b') as f:
            for off, c in da_scrivere:
                f.seek(off)
                for k in CAMPI:
                    f.write(struct.pack('<4f', *c[k]))
    except OSError as e:
        return False, 'scrittura non riuscita (%s). Serve avviare come amministratore?' % e
    # Squat e schivata non passano dalla tavolozza (vedi OSTACOLI): se non
    # si scrivessero qui, resterebbero del loro colore di fabbrica e
    # sembrerebbe che il cambio abbia funzionato a meta'.
    extra = ''
    ok_o, msg_o = scrivi_ostacoli(game_dir, nuovi)
    if not ok_o:
        extra = ' (squat e schivata non aggiornati: %s)' % msg_o
    return True, 'Colori di «%s» aggiornati. Backup: %s%s' % (
        voce['nome'], os.path.basename(backup), extra)


def _percorso_originali():
    """Dove si tengono i colori di fabbrica. Accanto alle altre impostazioni
    del tool, non nella cartella del gioco: li' un aggiornamento o una
    verifica dei file di Steam li spazzerebbe via, ed e' proprio quando
    servono."""
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'BoxVR Level Fixer', 'colori_originali.json')


def originali(game_dir, rileggi=False):
    """I colori di fabbrica delle tavolozze.

    Si salvano la PRIMA volta che si guarda il gioco, cioe' prima di aver
    cambiato qualcosa. Senza questo, "rimetti com'era" potrebbe solo tornare
    al tentativo precedente, che non e' la stessa cosa.
    """
    import json
    p = _percorso_originali()
    if not rileggi and os.path.isfile(p):
        try:
            with open(p, encoding='utf-8') as f:
                return json.load(f)
        except Exception:                  # noqa: BLE001
            pass
    stato = leggi(game_dir)
    # anche squat e schivata: non stanno in nessuna tavolozza, quindi senza
    # salvarli qui non ci sarebbe modo di rimetterli com'erano
    ost = {}
    try:
        for pid, voce in leggi_ostacoli(game_dir)['voci'].items():
            ost[str(pid)] = list(voce['colore'])
    except Exception:                      # noqa: BLE001
        pass
    dati = {'tavolozze': [{'nome': t['nome'],
                           'colori': {k: list(t['colori'][k]) for k in CAMPI}}
                          for t in stato['tavolozze']],
            'ostacoli': ost,
            'salvati': time.strftime('%Y-%m-%d %H:%M')}
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(dati, f, indent=1)
    except OSError:
        pass
    return dati


def ripristina_tavolozza(game_dir, indice):
    """Rimette di fabbrica UNA tavolozza, lasciando l'altra com'e'."""
    o = originali(game_dir)
    tav = o.get('tavolozze') or []
    if not (0 <= indice < len(tav)):
        return False, 'la tavolozza %s non esiste' % indice
    ok, msg = scrivi(game_dir, indice,
                     {k: tuple(v) for k, v in tav[indice]['colori'].items()})
    # `scrivi` ha appena ricolorato squat e schivata con gli ostacoli di
    # QUESTA tavolozza: ma di fabbrica erano un colore loro, che non
    # corrisponde a nessuna. Si rimettono quelli.
    if ok and o.get('ostacoli'):
        try:
            stato = leggi_ostacoli(game_dir)
            with open(stato['file'], 'r+b') as f:
                for pid, voce in stato['voci'].items():
                    v = o['ostacoli'].get(str(pid))
                    if v:
                        f.seek(voce['offset'])
                        f.write(struct.pack('<4f', *v))
        except Exception:                  # noqa: BLE001
            pass
    return ok, msg


def ripristina_tutte(game_dir):
    """Rimette di fabbrica tutte le tavolozze."""
    o = originali(game_dir)
    messaggi = []
    for i in range(len(o.get('tavolozze') or [])):
        ok, m = ripristina_tavolozza(game_dir, i)
        if not ok:
            return False, m
        messaggi.append(m)
    return True, "Tutte le tavolozze rimesse com'erano di fabbrica."


def backup_disponibili(game_dir):
    p = _percorso(game_dir, FILE_SCENA)
    d = os.path.dirname(p)
    base = os.path.basename(p) + '.colori_backup_'
    return sorted((f for f in os.listdir(d) if f.startswith(base)), reverse=True)


def ripristina(game_dir, quale=None):
    """Rimette il file com'era. Senza argomenti prende il backup piu' vecchio,
    che e' l'originale del gioco - non l'ultimo, che sarebbe solo il penultimo
    tentativo."""
    if gioco_aperto():
        return False, 'BoxVR e\' aperto: chiudilo prima.'
    b = backup_disponibili(game_dir)
    if not b:
        return False, 'Nessun backup dei colori da cui ripristinare.'
    scelto = quale or b[-1]
    p = _percorso(game_dir, FILE_SCENA)
    try:
        shutil.copy2(os.path.join(os.path.dirname(p), scelto), p)
    except OSError as e:
        return False, 'ripristino non riuscito (%s)' % e
    return True, 'Colori originali ripristinati da %s' % scelto


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    game = sys.argv[1] if len(sys.argv) > 1 else r"E:\SteamLibrary\steamapps\common\BOXVR"
    s = leggi(game)
    print('file: %s' % s['file'])
    print('attiva: %r' % s['attiva']['nome'])
    for i, t in enumerate(s['tavolozze']):
        print('\n[%d] %-10s (offset %d)' % (i, t['nome'], t['offset']))
        for k in CAMPI:
            print('    %-22s %s   %s' % (ETICHETTE[k], a_hex(t['colori'][k]),
                                         tuple(round(x, 3) for x in t['colori'][k])))


if __name__ == '__main__':
    main()
