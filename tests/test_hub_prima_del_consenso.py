"""Prima che i disclaimer siano accettati, l'hub non offre di toccare il gioco.

Le due schede laterali - colori dei bersagli e gestione playlist - scrivono
tutte e due nella libreria di BoxVR. Offrirle mentre si sta ancora leggendo
che cosa fa questo programma vuol dire proporre di modificare il gioco prima
che l'avviso che lo spiega sia stato accettato. Sono rimaste fuori dalla
regola quando sono state aggiunte, l'08/09/2026.

Controllo statico sulla pagina GENERATA, non sui pezzi: e' la pagina che
viene spedita, e i pezzi si possono comporre male senza che nessuno se ne
accorga.
"""
import io
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
PAGINA = os.path.join(os.path.dirname(QUI), 'web_migration_spike',
                      'dashboard_real', 'index.html')

ok = fail = 0


def check(desc, cond):
    global ok, fail
    if cond:
        ok += 1
        print('  OK   %s' % desc)
    else:
        fail += 1
        print('  FAIL %s' % desc)


def regola_che_nasconde(css, selettore):
    """C'e' una regola `body.su-disclaimer ... <selettore> ... display:none`?

    Si guardano i blocchi interi perche' i selettori sono raggruppati con la
    virgola: cercare la riga da sola direbbe di no anche quando c'e'.
    """
    for blocco in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
        sel, corpo = blocco.group(1), blocco.group(2)
        if 'display' not in corpo or 'none' not in corpo:
            continue
        for pezzo in sel.split(','):
            pezzo = ' '.join(pezzo.split())
            if pezzo.startswith('body.su-disclaimer') and selettore in pezzo:
                return True
    return False


def main():
    if not os.path.isfile(PAGINA):
        print('  FAIL la dashboard generata non esiste: %s' % PAGINA)
        return 1
    s = io.open(PAGINA, encoding='utf-8').read()
    css = '\n'.join(re.findall(r'<style>(.*?)</style>', s, re.S))
    # via i commenti PRIMA di spezzare i selettori: un commento che precede
    # un gruppo resta attaccato al primo selettore del gruppo, e quello
    # risulterebbe non trovato mentre gli altri della stessa regola si'
    # (successo su #patch-pill-wrap, che c'era e sembrava mancare)
    css = re.sub(r'/\*.*?\*/', ' ', css, flags=re.S)

    print('\n--- le schede esistono ---')
    check('la scheda dei colori c\'e\'', 'id="side-colori"' in s)
    check('la scheda delle playlist c\'e\'', 'id="side-playlist"' in s)
    check('hanno la classe comune dash-side',
          s.count('class="dash-side"') >= 2)

    print('\n--- e spariscono sui disclaimer ---')
    check('le schede laterali sono nascoste prima del consenso',
          regola_che_nasconde(css, '.dash-side'))

    print('\n--- quello che gia\' funzionava non si e\' rotto ---')
    for sel in ('#game-dir-bar', '.patch-pill', '#patch-pill-wrap'):
        check('%s resta nascosto prima del consenso' % sel,
              regola_che_nasconde(css, sel))

    print('\n--- la classe viene messa davvero ---')
    check('mostraSchermata accende body.su-disclaimer',
          re.search(r"classList\.toggle\(\s*'su-disclaimer'", s) is not None)

    print('\n%d ok, %d fail' % (ok, fail))
    return 1 if fail else 0


if __name__ == '__main__':
    sys.exit(main())
