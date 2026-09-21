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

"""Legge la tabella degli oggetti di un file .assets di Unity.

PERCHE' ESISTE. Per trovare qualcosa dentro un asset abbiamo sempre cercato
per pattern - una stringa nota, una sequenza di byte plausibile. Funziona
finche' si cerca del testo; non funziona per i NUMERI. Cercando i colori dei
bersagli in questo modo, `sharedassets7` ha risposto con 18.859 «coppie
plausibili» che erano mesh e texture lette come se fossero colori.

Un file .assets non e' un mucchio di byte: ha un indice. Header, elenco dei
tipi, e una tabella che per ogni oggetto dice dove comincia, quanto e' lungo e
di che tipo e'. Leggendo quello si arriva all'oggetto giusto per quello che e',
invece di indovinarlo.

Serve a due cose che il progetto vuole fare:

  - i COLORI dei bersagli, che stanno in un `MoveCueColorSwatch` (il gioco ha
    due tavolozze, e cambiano guantoni, bersagli, ostacoli ed effetti di
    impatto insieme);
  - la mappa `MoveActionToCueMap`, che decide quali combinazioni di
    mossa/mano producono un bersaglio - cioe' se si possono aggiungere colpi
    al repertorio.

FORMATO. Versione 17, Unity 2018.4.18f1. L'header e' big-endian, il resto
segue il byte di endianness (0 = little, ed e' il nostro caso).

    python assets_unity.py <file.assets>          elenca i tipi presenti
    python assets_unity.py <file.assets> <classe> gli oggetti di quella classe
"""
import io
import os
import struct
import sys

# I class id di Unity che ci servono. Non sono tutti: solo quelli che questo
# progetto incontra.
CLASSI = {
    1: 'GameObject', 4: 'Transform', 21: 'Material', 23: 'MeshRenderer',
    28: 'Texture2D', 33: 'MeshFilter', 43: 'Mesh', 48: 'Shader',
    83: 'AudioClip', 114: 'MonoBehaviour', 115: 'MonoScript',
    128: 'Font', 213: 'Sprite', 1001: 'PrefabInstance',
}


class Lettore(object):
    """Scorre i byte tenendo conto dell'allineamento, come fa Unity."""

    def __init__(self, dati, pos=0, little=True):
        self.d = dati
        self.i = pos
        self.e = '<' if little else '>'

    def u32(self):
        v = struct.unpack_from(self.e + 'I', self.d, self.i)[0]
        self.i += 4
        return v

    def i32(self):
        v = struct.unpack_from(self.e + 'i', self.d, self.i)[0]
        self.i += 4
        return v

    def i64(self):
        v = struct.unpack_from(self.e + 'q', self.d, self.i)[0]
        self.i += 8
        return v

    def i16(self):
        v = struct.unpack_from(self.e + 'h', self.d, self.i)[0]
        self.i += 2
        return v

    def byte(self):
        v = self.d[self.i]
        self.i += 1
        return v

    def stringa_c(self):
        fine = self.d.index(b'\x00', self.i)
        s = self.d[self.i:fine].decode('utf-8', 'replace')
        self.i = fine + 1
        return s

    def stringa(self):
        """Stringa con lunghezza davanti, allineata a 4 - il formato che Unity
        usa dentro gli oggetti."""
        n = self.i32()
        s = self.d[self.i:self.i + n].decode('utf-8', 'replace')
        self.i += n
        self.allinea()
        return s

    def allinea(self, a=4):
        r = self.i % a
        if r:
            self.i += a - r


class FileAssets(object):
    """Un .assets aperto: header letto, oggetti indicizzati."""

    def __init__(self, percorso):
        self.percorso = percorso
        with open(percorso, 'rb') as f:
            self.raw = f.read()
        self._leggi_header()
        self._leggi_tipi()
        self._leggi_oggetti()

    # ------------------------------------------------------------------
    def _leggi_header(self):
        h = Lettore(self.raw, 0, little=False)
        self.metadata_size = h.u32()
        self.file_size = h.u32()
        self.versione = h.u32()
        self.data_offset = h.u32()
        if self.versione >= 9:
            self.little = (h.byte() == 0)
            h.i += 3
        else:
            self.little = False
        if self.versione != 17:
            raise ValueError('versione %d non gestita (atteso 17)' % self.versione)
        self.pos_meta = h.i

    def _leggi_tipi(self):
        r = Lettore(self.raw, self.pos_meta, self.little)
        self.unity = r.stringa_c()
        self.piattaforma = r.i32()
        self.type_tree = bool(r.byte())
        n = r.i32()
        self.tipi = []
        for _ in range(n):
            class_id = r.i32()
            r.byte()                       # is_stripped
            script_index = r.i16()
            if class_id == 114:            # MonoBehaviour: hash dello script
                r.i += 16
            r.i += 16                      # hash del tipo
            if self.type_tree:
                raise ValueError('type tree presente: non gestito')
            self.tipi.append({'class_id': class_id, 'script_index': script_index})
        self.pos_oggetti = r.i

    def _leggi_oggetti(self):
        r = Lettore(self.raw, self.pos_oggetti, self.little)
        n = r.i32()
        r.allinea()
        self.oggetti = []
        for _ in range(n):
            path_id = r.i64()
            inizio = r.u32()
            lung = r.u32()
            tipo = r.i32()
            t = self.tipi[tipo] if 0 <= tipo < len(self.tipi) else {'class_id': -1}
            self.oggetti.append({
                'path_id': path_id,
                'inizio': self.data_offset + inizio,
                'lunghezza': lung,
                'class_id': t['class_id'],
                'classe': CLASSI.get(t['class_id'], 'class%d' % t['class_id']),
                'script_index': t.get('script_index', -1),
            })

    # ------------------------------------------------------------------
    def dati(self, oggetto):
        i = oggetto['inizio']
        return self.raw[i:i + oggetto['lunghezza']]

    def nome(self, oggetto):
        """Il campo m_Name, che quasi tutti gli oggetti hanno per primo."""
        try:
            r = Lettore(self.dati(oggetto), 0, self.little)
            s = r.stringa()
            return s if s and all(32 <= ord(c) < 127 for c in s) else ''
        except Exception:                  # noqa: BLE001
            return ''

    def per_classe(self, nome_classe):
        return [o for o in self.oggetti if o['classe'] == nome_classe]

    def riepilogo(self):
        conta = {}
        for o in self.oggetti:
            conta[o['classe']] = conta.get(o['classe'], 0) + 1
        return sorted(conta.items(), key=lambda x: -x[1])


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 2:
        print(__doc__.strip().splitlines()[-3].strip())
        return
    f = FileAssets(sys.argv[1])
    print('%s  (Unity %s, versione %d, %d oggetti)'
          % (os.path.basename(f.percorso), f.unity, f.versione, len(f.oggetti)))
    if len(sys.argv) < 3:
        print('\ntipi presenti:')
        for classe, n in f.riepilogo():
            print('   %-22s %d' % (classe, n))
        return
    voluta = sys.argv[2]
    trovati = f.per_classe(voluta)
    print('\n%d oggetti di classe %s:' % (len(trovati), voluta))
    for o in trovati[:60]:
        print('   path %-22d offset %-10d %6d byte  %s'
              % (o['path_id'], o['inizio'], o['lunghezza'], f.nome(o)))


if __name__ == '__main__':
    main()
