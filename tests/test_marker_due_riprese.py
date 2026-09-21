"""Marker registrati in due riprese: non devono sfasarsi fra loro.

Il difetto segnalato il 10/09: si registra un pezzo, si mette in pausa, ci
si sposta avanti e si registra ancora - e in gioco i colpi della seconda
ripresa arrivano fuori tempo rispetto ai primi, mentre nel tool sembra
tutto a posto.

La causa: la compensazione personale veniva sottratta AL MOMENTO della
marcatura, e ri-imparata a ogni stop. Prima ripresa compensata con B0,
seconda con B1: i due gruppi finivano distanti B1-B0, che alla prima
calibrazione e' l'intera compensazione. Nel tool non si vede perche'
l'anteprima disegna i marker dove sono salvati.

Qui si simula esattamente quella sequenza e si pretende che i due gruppi
restino sulla stessa scala.
"""
import importlib.util
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
sys.path.insert(0, RADICE)

ok = fail = 0


def check(desc, cond):
    global ok, fail
    if cond:
        ok += 1
        print('  OK   %s' % desc)
    else:
        fail += 1
        print('  FAIL %s' % desc)


def carica_app():
    p = os.path.join(RADICE, 'web_migration_spike', 'genera_real', 'app.py')
    spec = importlib.util.spec_from_file_location('genera_app_test', p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    app = carica_app()

    # Le impostazioni non si toccano sul serio: la calibrazione vive in un
    # dizionario finto, che il test muove a mano fra una ripresa e l'altra.
    finte = {'sidecar_bias_s': 0.150, 'sidecar_bias_v': app.SIDECAR_BIAS_VERSIONE}
    app._load_settings = lambda: dict(finte)
    app._save_sidecar_bias = lambda b, n: finte.update(
        {'sidecar_bias_s': b, 'sidecar_bias_n': n,
         'sidecar_bias_v': app.SIDECAR_BIAS_VERSIONE})
    # l'analisi serve solo a _learn_sidecar_bias, che cerca gli onset
    app.get_analysis = lambda k: {'analysis': {'onsets': [float(x) for x in range(0, 200)]}}

    api = app.Api()
    K = 'brano-di-prova'
    app._sidecar_markers.clear()
    app._sidecar_bias_brano.clear()

    print('\n--- prima ripresa (calibrazione a 150 ms) ---')
    api.sidecar_start_record(K, 0.0)
    for grezzo in (10.30, 11.30, 12.30):
        api.sidecar_mark(K, grezzo)
    primi = list(app._sidecar_markers[K])
    check('tre marker salvati', len(primi) == 3)
    check('compensati di 150 ms',
          all(abs((g - m) - 0.150) < 1e-9
              for g, m in zip((10.30, 11.30, 12.30), primi)))

    # lo stop fa imparare: la calibrazione cambia
    api.sidecar_stop_record(K)
    nuova = finte['sidecar_bias_s']
    print('     la calibrazione e\' passata da 0.150 a %.3f' % nuova)
    check('la calibrazione e\' davvero cambiata', abs(nuova - 0.150) > 1e-6)

    print('\n--- seconda ripresa, piu\' avanti nel brano ---')
    api.sidecar_start_record(K, 60.0)          # non cancella i primi tre
    check('i primi tre sono ancora li\'', len(app._sidecar_markers[K]) == 3)
    for grezzo in (70.30, 71.30, 72.30):
        api.sidecar_mark(K, grezzo)
    secondi = app._sidecar_markers[K][3:]
    check('altri tre marker salvati', len(secondi) == 3)

    scarto_primi = [g - m for g, m in zip((10.30, 11.30, 12.30), primi)]
    scarto_secondi = [g - m for g, m in zip((70.30, 71.30, 72.30), secondi)]
    differenza_ms = abs(scarto_primi[0] - scarto_secondi[0]) * 1000.0
    print('     compensazione: prima ripresa %.1f ms, seconda %.1f ms'
          % (scarto_primi[0] * 1000, scarto_secondi[0] * 1000))
    check('le due riprese usano LA STESSA compensazione (era il difetto)',
          differenza_ms < 0.001)

    print('\n--- cancellare libera la compensazione congelata ---')
    api.sidecar_clear(K)
    check('la compensazione congelata e\' stata dimenticata',
          K not in app._sidecar_bias_brano)
    api.sidecar_start_record(K, 0.0)
    api.sidecar_mark(K, 5.0)
    usata = 5.0 - app._sidecar_markers[K][0]
    check('il brano riparte dalla calibrazione corrente',
          abs(usata - finte['sidecar_bias_s']) < 1e-9)

    print('\n--- lo scenario vero: prima calibrazione, da zero ---')
    # E' il caso in cui il difetto mordeva di piu': nessuna calibrazione
    # ancora fatta, quindi la prima ripresa non veniva compensata affatto e
    # la seconda si ritrovava addosso l'intera compensazione appena
    # imparata. Misurato col codice di prima: 300 ms fra i due gruppi.
    finte.clear()
    finte.update({'sidecar_bias_s': 0.0, 'sidecar_bias_n': 0,
                  'sidecar_bias_v': app.SIDECAR_BIAS_VERSIONE})
    app._sidecar_markers.clear()
    app._sidecar_bias_brano.clear()
    api.sidecar_start_record(K, 0.0)
    for grezzo in (10.30, 11.30, 12.30):
        api.sidecar_mark(K, grezzo)
    prima = 10.30 - app._sidecar_markers[K][0]
    api.sidecar_stop_record(K)
    api.sidecar_start_record(K, 60.0)
    for grezzo in (70.30, 71.30, 72.30):
        api.sidecar_mark(K, grezzo)
    dopo = 70.30 - app._sidecar_markers[K][3]
    print('     compensazione: 1a ripresa %.1f ms, 2a ripresa %.1f ms'
          % (prima * 1000, dopo * 1000))
    check('nessuno sfasamento fra le due riprese (col codice di prima: 300 ms)',
          abs(prima - dopo) * 1000 < 0.001)

    print('\n--- la calibrazione non si autoannulla ---')
    # Chi marca in ritardo costante: il grezzo cade 200 ms dopo l'onset.
    # Imparando dai marker GIA' compensati lo scarto risultava zero e la
    # compensazione scivolava verso lo zero a ogni sessione.
    finte.clear()
    finte.update({'sidecar_bias_s': 0.200, 'sidecar_bias_n': 20,
                  'sidecar_bias_v': app.SIDECAR_BIAS_VERSIONE})
    app._sidecar_markers.clear()
    app._sidecar_bias_brano.clear()
    api.sidecar_start_record(K, 0.0)
    for onset in range(20, 40):
        api.sidecar_mark(K, onset + 0.200)
    api.sidecar_stop_record(K)
    print('     dopo una sessione perfettamente in ritardo di 200 ms: %.3f'
          % finte['sidecar_bias_s'])
    check('resta intorno ai 200 ms invece di scivolare verso zero',
          abs(finte['sidecar_bias_s'] - 0.200) < 0.02)

    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
