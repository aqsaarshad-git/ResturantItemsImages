"""Check each API key in .env and that the configured model names exist.

Run from backend/:  .venv\\Scripts\\python -m scripts.check_keys
Makes cheap calls only: lists models and runs one Brave search. No image is generated.
"""

import httpx

from app.config import get_settings

s = get_settings()


def check_gemini() -> None:
    if not s.gemini_api_key:
        print("Gemini : no key (mock mode)")
        return
    from google import genai

    client = genai.Client(api_key=s.gemini_api_key)
    names = sorted(m.name.removeprefix("models/") for m in client.models.list())
    flash = [n for n in names if "flash" in n]
    print(f"Gemini : key OK, {len(names)} models. Flash models: {', '.join(flash) or '(none)'}")
    for label, model in (("read", s.gemini_read_model), ("verify", s.gemini_verify_model)):
        ok = model in names
        print(f"         {label} model '{model}': {'found' if ok else 'NOT FOUND - pick one from the list above'}")
        if ok:
            r = client.models.generate_content(model=model, contents="Reply with the word OK.")
            print(f"         test call -> {(r.text or '').strip()[:20]!r}")


def check_brave() -> None:
    if not s.brave_api_key:
        print("Brave  : no key (mock mode)")
        return
    r = httpx.get(
        "https://api.search.brave.com/res/v1/images/search",
        params={"q": "chicken biryani dish", "count": 3},
        headers={"Accept": "application/json", "X-Subscription-Token": s.brave_api_key},
        timeout=15,
    )
    if r.status_code != 200:
        print(f"Brave  : FAILED HTTP {r.status_code}: {r.text[:200]}")
        return
    print(f"Brave  : key OK, image search returned {len(r.json().get('results', []))} results")


def check_openai() -> None:
    if not s.openai_api_key:
        print("OpenAI : no key (mock mode)")
        return
    from openai import OpenAI

    client = OpenAI(api_key=s.openai_api_key)
    names = sorted(m.id for m in client.models.list())
    image_models = [n for n in names if "image" in n]
    found = s.openai_image_model in names
    print(f"OpenAI : key OK. Image models: {', '.join(image_models) or '(none)'}")
    print(f"         image model '{s.openai_image_model}': {'found' if found else 'NOT FOUND - pick one above'}")
    print("         (billing is only confirmed by a real generation — try a dish in the app)")


for fn in (check_gemini, check_brave, check_openai):
    try:
        fn()
    except Exception as exc:  # report and keep going
        print(f"{fn.__name__}: FAILED - {exc}")
