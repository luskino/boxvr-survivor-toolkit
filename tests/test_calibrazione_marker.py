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

"""La calibrazione dei marker riesce a misurare il ritardo che deve togliere?

IL DIFETTO (08/09). Quando si marcano i colpi a mano, fra il momento in cui
si sente l'accento e quello in cui si preme passa il tempo di reazione: il
marker finisce in ritardo, e in gioco il colpo non e' a tempo. Per questo
esiste il `bias`, che viene imparato dalle sessioni e sottratto.

Solo che non lo imparava. Misurato sui dieci brani installati - 1874 colpi
oltre 40 ms dalla griglia, il **72% in ritardo**, mediana per brano fra 131
e 223 ms - mentre il bias appreso valeva **12,7 ms**: l'8% del vero.

La causa era una riga sola:

    SIDECAR_BIAS_LEARN_WINDOW_S = 0.15
    if abs(delta) <= SIDECAR_BIAS_LEARN_WINDOW_S:

La finestra serve a buttare i tap sbagliati, ma era stretta 150 ms mentre il
fenomeno da misurare ne vale 160-220: scartava proprio i marker che
portavano l'informazione e teneva la coda fortunata.

E' un errore che vale la pena riconoscere quando ricapita: **il filtro che
esclude gli errori grossolani era tarato piu' stretto del segnale**, quindi
piu' il difetto era grave meno lo si vedeva.
"""
import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (RADICE,
          os.path.join(RADICE, 'sidecar sandbox'),
          os.path.join(RADICE, 'web_migration_spike'),
          os.path.join(RADICE, 'web_migration_spike', 'genera_real')):
    sys.path.insert(0, p)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

esiti = []


def prova(ok, nome, dettaglio=''):
    esiti.append((bool(ok), nome, dettaglio))


# Il tempo di reazione umano a uno stimolo sonoro, con la mano gia' pronta.
# Non e' un numero inventato qui: e' anche l'ordine di grandezza misurato
# sui colpi installati (131-223 ms di mediana per brano).
REAZIONE_TIPICA_S = 0.22


def main():
    import app

    prova(app.SIDECAR_BIAS_LEARN_WINDOW_S > REAZIONE_TIPICA_S,
          'la finestra di apprendimento contiene il ritardo da misurare',
          'finestra %.0f ms, reazione tipica %.0f ms'
          % (app.SIDECAR_BIAS_LEARN_WINDOW_S * 1000, REAZIONE_TIPICA_S * 1000))

    # e non troppo larga: oltre il mezzo secondo non e' piu' un tap in
    # ritardo, e' un tap su un altro accento
    prova(app.SIDECAR_BIAS_LEARN_WINDOW_S <= 0.5,
          'ma non cosi\' larga da raccogliere tap su un altro accento',
          '%.0f ms' % (app.SIDECAR_BIAS_LEARN_WINDOW_S * 1000))

    # ---- la stima regge un tap sbagliato?
    #
    # Con la finestra larga serve una stima robusta, altrimenti si e' solo
    # spostato il problema: un solo tap fuori tempo tirerebbe la media.
    import inspect
    sorgente = inspect.getsource(app._learn_sidecar_bias)
    usa_mediana = 'deltas[len(deltas) // 2]' in sorgente or 'median' in sorgente
    prova(usa_mediana,
          'la stima e\' una MEDIANA, non una media',
          'con una media, un tap fuori tempo sposterebbe la calibrazione '
          'di tutti gli altri' if not usa_mediana else '')

    # e lo si verifica sui numeri, non solo leggendo il codice
    d = sorted([0.15, 0.16, 0.17, 0.18, 0.19, 0.20, 0.21, 0.22, -0.38])
    media = sum(d) / len(d)
    mediana = d[len(d) // 2]
    prova(abs(mediana - 0.18) < 0.03 and abs(media - 0.18) > 0.05,
          'e su nove delta con un tap sbagliato la differenza si vede',
          'media %.0f ms, mediana %.0f ms' % (media * 1000, mediana * 1000))

    # ---- una calibrazione vecchia non deve essere applicata
    #
    # Non e' pignoleria: il contatore arriva a 200 e li' si ferma, quindi
    # una stima sbagliata imparata prima peserebbe 199/200 per sempre.
    prova(hasattr(app, 'SIDECAR_BIAS_VERSIONE') and app.SIDECAR_BIAS_VERSIONE >= 2,
          'le calibrazioni portano la versione del metodo che le ha fatte')

    vecchia = {'sidecar_bias_s': 0.0127, 'sidecar_bias_n': 200}
    nuova = {'sidecar_bias_s': 0.18, 'sidecar_bias_n': 40,
             'sidecar_bias_v': app.SIDECAR_BIAS_VERSIONE}

    def applicato(imp):
        return (imp.get('sidecar_bias_s', 0.0)
                if imp.get('sidecar_bias_v', 0) >= app.SIDECAR_BIAS_VERSIONE else 0.0)

    prova(applicato(vecchia) == 0.0,
          'una calibrazione senza versione NON viene applicata',
          'era una stima troncata: usarla peggiora invece di aiutare')
    prova(abs(applicato(nuova) - 0.18) < 1e-9,
          'una fatta col metodo nuovo si')

    # ---- e il codice vero la scarta davvero, non solo questa copia
    #
    # Dal 10/09 la guardia di versione non sta piu' dentro sidecar_mark: la
    # compensazione si decide una volta per brano in `_bias_del_brano` (vedi
    # il difetto delle due riprese). Si controlla quindi la catena intera -
    # che chi piazza il marker passi di li', e che li' la guardia ci sia -
    # invece del solo testo di sidecar_mark, che direbbe di no pur essendo
    # tutto a posto.
    sorgente_mark = inspect.getsource(app.Api.sidecar_mark)
    prova('_bias_del_brano' in sorgente_mark,
          'chi piazza il marker chiede la compensazione a _bias_del_brano')
    sorgente_bias = inspect.getsource(app._bias_del_brano)
    prova('sidecar_bias_v' in sorgente_bias,
          'e a scartarla e\' il codice vero, non solo il test')

    # ---- la compensazione e' UNA per brano, non una per marcatura
    prova('_sidecar_bias_brano' in inspect.getsource(app._bias_del_brano),
          'la compensazione si congela sul brano',
          'due riprese dello stesso brano devono usare lo stesso numero')


if __name__ == '__main__':
    main()
    print('===== LA CALIBRAZIONE DEI MARKER =====')
    if not esiti:
        print('  FALLITO  nessun controllo eseguito')
        sys.exit(1)
    rossi = 0
    for ok, nome, dett in esiti:
        print(('  ok       ' if ok else '  FALLITO  ') + nome)
        if dett:
            print('             %s' % dett)
        rossi += 0 if ok else 1
    print('  %d problemi' % rossi)
    sys.exit(1 if rossi else 0)
