# -*- coding: utf-8 -*-
"""Genera le voci di dizionario per i testi ancora non tradotti, prendendo le
chiavi ESATTAMENTE dal markup (JSON-encoded). Scriverle a mano non funziona:
apostrofi tipografici, emoji e a-capo non combaciano quasi mai."""
import io
import json
import re
import html as _html
import os

# Dove sta questo file, non dove sta la cartella di chi l'ha scritto: lo
# script vive in web_migration_spike/_build_correggi/, quindi le pagine
# sono sempre una cartella sopra e il pezzo condiviso e' qui accanto.
QUI = os.path.dirname(os.path.abspath(__file__))
SPIKE = os.path.dirname(QUI)

# traduzioni per i testi rimasti (le chiavi le prendo dal file, non le scrivo)
TRAD = {
  'Svuota': 'Clear list',
  'Questa parte del tool crea un workout completamente nuovo': 'GENERA_COPY',
  'Questa parte del tool migliora i livelli di intensit': 'CORREGGI_COPY',
  'Tieni presente: agisce solo dove BoxVR': 'CORREGGI_NOTA',
  'Ti permette di migliorare i workout custom': 'D1_COSA',
  'un progetto amatoriale a quattro mani': 'D1_COME',
  'Disclaimer Legale': 'D1_LEGALE',
  'integra API e librerie locali': 'D2_DATI',
  'dance/EDM/Techno': 'D2_BPM',
  'fine della storia': 'PILLOLA_BLU',
  'resti nel paese delle meraviglie': 'PILLOLA_ROSSA',
  'Basilare, tenta di migliorare': 'TILE_CORREGGI',
  'Crea allenamenti nuovi da zero': 'TILE_GENERA',
}

TESTI = {
 'GENERA_COPY': "This part of the tool builds a completely new workout from an mp3: it analyses the audio with the same kind of beat detection BoxVR uses, and builds phases that cover the whole track, without the silent gaps the original workouts sometimes leave. You can pick an intensity preset, preview how the workout would be split before generating it, listen to it with a click track, and name the playlist to generate several tracks together and merge them into one continuous session.",
 'CORREGGI_COPY': "This part of the tool improves the intensity levels BoxVR already assigned to an existing workout: it analyses the real audio, compares them with the original and proposes a version more consistent with the track's rhythm. You can choose how many events to treat as pure punches, how much safety margin to keep in the corrections, listen to the result with a click track, and decide whether to save just a report or replace the files (with an automatic backup).",
 'CORREGGI_NOTA': "Note: it only acts where BoxVR already created segments - it does not fill the gaps the game left empty. Use Generate for that.",
 'D1_COSA': "It lets you improve custom workouts imported through BoxVR's official processing, and create genuinely new custom levels from your own audio files.",
 'D1_COME': "It is an amateur project made by two pairs of hands: design, UX/UI flows and testing by a user like you; programming and builds developed with the help of Artificial Intelligence.",
 'D1_LEGALE': "Legal disclaimer: this is a fan-made, non-profit project with no affiliation to the original creators of BoxVR. You use the software at your own risk and under your own responsibility.",
 'D2_DATI': ", it integrates local APIs and libraries to manage all of its parts; if it struggles to detect a track's BPM it may ask whether YOU want to look up the exact values online.",
 'D2_BPM': "(dance/EDM/Techno tracks), so expect occasional bugs or desync with other kinds of music - report them and they will be fixed as soon as possible.",
 'PILLOLA_BLU': ": end of story. Tomorrow you wake up in your bed and believe whatever you want to believe.",
 'PILLOLA_ROSSA': ": you stay in Wonderland, and I show you how deep the rabbit hole goes.\"",
 'TILE_CORREGGI': "Basic: it tries to improve as much as possible the intensity levels BoxVR has already created. You may need to fix and test a workout a few times before reaching the quality you want.",
 'TILE_GENERA': "Create brand new workouts from scratch, with punches placed precisely on beats and drops that do not change every time you play the workout. Requires a small, reversible change to the game.",
}

def _pagina(cartella):
    return os.path.join(SPIKE, cartella, 'index.html')


FILE = [
    (_pagina('genera_real'), 'GENERA'),
    (_pagina('correggi_real'), 'CORREGGI'),
    (_pagina('dashboard_real'), 'DASHBOARD'),
]

trovate = {}
for percorso, nome in FILE:
    s = io.open(percorso, encoding='utf-8').read()
    s = re.sub(r'<script\b.*?</script>', ' ', s, flags=re.S)
    s = re.sub(r'<style\b.*?</style>', ' ', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', ' ', s, flags=re.S)
    s = re.sub(r'<p class="not-wired-note".*?</p>', ' ', s, flags=re.S)
    s = re.sub(r'<title>.*?</title>', ' ', s, flags=re.S)
    for pezzo in re.split(r'<[^>]+>', s):
        t = _html.unescape(pezzo).strip()
        if len(t) < 4:
            continue
        for frammento, etichetta in TRAD.items():
            if frammento in t:
                testo = TESTI.get(etichetta, etichetta)
                trovate[t] = testo

righe = []
for k in sorted(trovate, key=len):
    righe.append('    %s:\n      %s,' % (json.dumps(k, ensure_ascii=False),
                                         json.dumps(trovate[k], ensure_ascii=False)))
blocco = '\n    // --- chiavi prese direttamente dal markup (vedi\n' \
         '    //     _build_correggi/genera_chiavi_mancanti.py) ---\n' + '\n'.join(righe) + '\n'

p = os.path.join(QUI, 'i18n.js.part')
s = io.open(p, encoding='utf-8').read()
if 'chiavi prese direttamente dal markup' in s:
    print('gia inserite')
else:
    i = s.index('\n  };')
    s = s[:i] + '\n' + blocco + s[i:]
    io.open(p, 'w', encoding='utf-8', newline='').write(s)
    print('inserite %d voci con le chiavi esatte' % len(trovate))

# rimetto il dizionario aggiornato dentro genera_real
g = _pagina('genera_real')
t = io.open(g, encoding='utf-8').read()
nuovo = io.open(p, encoding='utf-8').read()
i = t.index('  // ===================== Traduzione IT/EN =====================')
# Il confine di sotto e' la fine di CIO' CHE SI SCRIVE, non
# `window.stringheNonTradotte`: il pezzo condiviso continua oltre, fino in
# fondo al MutationObserver, e fermandosi prima quella coda finiva due volte
# nella pagina. Due `let _pendente` nello stesso scope sono un SyntaxError e
# lo script della pagina moriva tutto (trovato da audit_codice.py il 21/09).
CODA = '  }).observe(document.documentElement, ' \
       '{childList: true, subtree: true, characterData: true});\n'
j = t.index('  window.stringheNonTradotte = stringheNonTradotte;', i)
k = t.find(CODA, j)
j = (k + len(CODA)) if k != -1 else (
    j + len('  window.stringheNonTradotte = stringheNonTradotte;\n'))
io.open(g, 'w', encoding='utf-8', newline='').write(t[:i] + nuovo + t[j:])
print('genera_real aggiornato')
