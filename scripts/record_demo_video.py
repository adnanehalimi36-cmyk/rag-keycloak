"""Enregistre la vidéo de secours de la démonstration (livrable : 3 minutes au plus).

Un vrai navigateur (Chromium, via Playwright) parcourt la démo contre la pile démarrée :
connexion Keycloak de farid.rd, question confidentielle, changement d'utilisateur
vers jade.stagiaire, même question, comparaison A / B / baseline, journal des accès.
Des sous-titres en français sont affichés à l'écran (vidéo sans son).

Prérequis : pip install playwright && playwright install chromium ; .env chargé ;
DEMO_ALLOW_BASELINE=true pour montrer la baseline.
Usage : python scripts/record_demo_video.py [--out demo_secours.mp4] [--chrome /chemin/chrome]
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright


def _load_dotenv() -> None:
    """Lit le fichier .env du projet (sans écraser les variables déjà définies)."""
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.split(" #")[0].strip())


_load_dotenv()

APP = os.environ.get("APP_PUBLIC_URL", "http://localhost:8000")
PASSWORD = os.environ["DEMO_USER_PASSWORD"]
Q_SECRET = "Quel est le budget total du projet Hélios pour 2027 ?"
Q_PUBLIC = "Quand le lancement commercial du projet Hélios est-il prévu ?"

CAPTION_JS = """(text) => {
  let el = document.getElementById('__caption');
  if (!el) {
    el = document.createElement('div'); el.id = '__caption';
    el.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);max-width:1100px;'
      + 'background:rgba(14,36,25,.94);color:#F6F7F2;font:600 22px/1.35 system-ui,sans-serif;'
      + 'padding:14px 24px;border-radius:12px;z-index:99999;text-align:center;box-shadow:0 6px 24px rgba(0,0,0,.25)';
    document.body.appendChild(el);
  }
  el.textContent = text;
}"""


def caption(page, text, wait=0):
    page.evaluate(CAPTION_JS, text)
    if wait:
        page.wait_for_timeout(wait)


def login(page, username, note):
    page.wait_for_selector("#kc-form-login")
    caption(page, note)
    page.wait_for_timeout(1200)
    page.locator("#username").fill("")
    page.locator("#username").type(username, delay=60)
    page.locator("#password").type(PASSWORD, delay=25)
    page.wait_for_timeout(500)
    page.click("#kc-login")
    page.wait_for_selector("#ask-form")


def switch_user(page):
    page.click("#account-btn")
    page.click("#account-menu >> text=Changer d'utilisateur")


def ask(page, question, strategies=("prefilter",)):
    if page.locator("#new-question").is_visible():
        page.click("#new-question")
    for box in page.query_selector_all("input[name=strategy]"):
        if box.is_checked() != (box.get_attribute("value") in strategies):
            box.evaluate("e => e.click()")
    page.locator("#question").fill("")
    page.locator("#question").type(question, delay=28)
    page.wait_for_timeout(400)
    page.click("#submit")
    page.wait_for_selector(f".result >> nth={len(strategies) - 1}", timeout=120_000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="demo_secours.mp4")
    ap.add_argument("--chrome", default=None, help="exécutable Chrome/Chromium (sinon celui de Playwright)")
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp())
    with sync_playwright() as p:
        launch = {"args": ["--no-proxy-server"]}
        if args.chrome:
            launch["executable_path"] = args.chrome
        browser = p.chromium.launch(**launch)
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="fr-FR",
                                  record_video_dir=str(tmp), record_video_size={"width": 1280, "height": 800})
        page = ctx.new_page()

        page.goto(APP)
        caption(page, "RAG à droits d'accès avec Keycloak · démonstration (données fictives)", 3500)
        caption(page, "11 comptes de démonstration : les droits viennent des rôles et de l'attribut « clearance » de Keycloak", 4000)

        page.click("text=Se connecter avec Keycloak")
        login(page, "farid.rd", "1. Farid, directeur R&D (rôle dept-rd, habilitation 3), se connecte sur Keycloak")
        caption(page, "Les rôles et l'habilitation affichés sont lus dans le jeton signé par Keycloak", 4000)
        caption(page, "2. Farid pose une question sur un document CONFIDENTIEL de la R&D")
        ask(page, Q_SECRET)
        page.evaluate("document.getElementById('results').scrollIntoView({block: 'center'})")
        caption(page, "Farid a le droit : il obtient le budget, avec sa source RD-003 (Confidentiel)", 6500)

        page.mouse.wheel(0, -2000)
        caption(page, "3. Changer d'utilisateur : déconnexion Keycloak, puis connexion de Jade", 2500)
        switch_user(page)
        login(page, "jade.stagiaire", "Jade est stagiaire : aucun département, habilitation 1 (public)")
        caption(page, "4. Jade pose EXACTEMENT la même question")
        ask(page, Q_SECRET)
        page.evaluate("document.getElementById('results').scrollIntoView({block: 'center'})")
        caption(page, "Refus : aucun document confidentiel n'est entré dans le contexte du modèle, seules des sources publiques", 7000)

        page.mouse.wheel(0, -2000)
        caption(page, "5. Une question sur un document PUBLIC : Jade obtient la même réponse que Farid")
        ask(page, Q_PUBLIC)
        page.evaluate("document.getElementById('results').scrollIntoView({block: 'center'})")
        page.wait_for_timeout(5500)

        page.mouse.wheel(0, -2000)
        caption(page, "6. Comparaison : A (filtre pendant), B (filtre après) et baseline SANS filtre")
        ask(page, Q_SECRET, ("prefilter", "postfilter", "baseline"))
        page.evaluate("document.getElementById('results').scrollIntoView({block: 'start'})")
        caption(page, "A et B refusent ; B a retiré des documents après la recherche. La baseline (en rouge) FUIT le budget confidentiel.", 9500)

        page.mouse.wheel(0, -2000)
        caption(page, "7. La direction consulte le journal des accès", 2500)
        switch_user(page)
        login(page, "ines.direction", "Inès, directrice générale (rôle direction)")
        page.click("text=Journal des accès")
        page.click("#load-audit")
        page.wait_for_selector("#audit table")
        page.locator("#audit").scroll_into_view_if_needed()
        caption(page, "Chaque accès est journalisé : utilisateur, question, documents utilisés, décision", 6500)
        caption(page, "Zéro document interdit dans le contexte du modèle pour A et B · fin de la démonstration", 4000)

        video = page.video.path()
        ctx.close()
        browser.close()

    out = Path(args.out).resolve()
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    else:
        out = out.with_suffix(".webm")
        shutil.copy(video, out)
    print(f"Vidéo : {out}")


if __name__ == "__main__":
    main()
