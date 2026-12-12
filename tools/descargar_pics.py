"""Baja a pics/ la imagen de cada carta de EDOPro que todavía no esté en el repositorio.
Lista de cartas: todas las cdb de ProjectIgnis/BabelCDB (oficiales, anime/manga, etc.) + la cdb del server de 4RMAss.
Imágenes: las cartas propias de 4RMAss salen de cartas-edopro/pics; el resto, del servidor de imágenes de EDOPro
(y, si falta allí, de YGOPRODeck)."""
import concurrent.futures as cf, json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request

PICS = "pics"
EDOPRO = "https://pics.projectignis.org:2096/pics/{}.jpg"
YGOPRODECK = "https://images.ygoprodeck.com/images/cards/{}.jpg"
PROPIAS = "https://raw.githubusercontent.com/4RMAss/cartas-edopro/main/pics/{}.jpg"
CDB_SERVER = "https://raw.githubusercontent.com/4RMAss/cartas-edopro/main/expansions/anime-server-4rmass.cdb"
BABEL = "https://api.github.com/repos/ProjectIgnis/BabelCDB/contents"
LOTE = 2000  # imágenes por commit/push
UA = {"User-Agent": "pics-edopro (4RMAss)"}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    return None


def ids_de(cdb_bytes):
    with tempfile.NamedTemporaryFile(suffix=".cdb") as f:
        f.write(cdb_bytes)
        f.flush()
        return {r[0] for r in sqlite3.connect(f.name).execute("select id from datas")}


def git(*a):
    subprocess.run(["git", *a], check=True)


def main():
    os.makedirs(PICS, exist_ok=True)
    todas, propias = set(), set()
    for item in json.loads(get(BABEL)):
        if item["name"].endswith(".cdb"):
            data = get(item["download_url"])
            if data:
                n = ids_de(data)
                todas |= n
                print(f"{item['name']}: {len(n)} cartas")
    data = get(CDB_SERVER)
    if data:
        propias = ids_de(data)
        todas |= propias
        print(f"anime-server-4rmass.cdb: {len(propias)} cartas")
    ya = {f[:-4] for f in subprocess.run(["git", "ls-files", PICS], capture_output=True, text=True).stdout.split()
          for f in [os.path.basename(f)] if f.endswith(".jpg")}
    falta = sorted(i for i in todas if str(i) not in ya)
    print(f"{len(todas)} cartas, {len(ya)} ya están, faltan {len(falta)}")

    def bajar(i):
        urls = [PROPIAS] if i in propias else []
        urls += [EDOPRO, YGOPRODECK]
        for u in urls:
            img = get(u.format(i))
            if img and img[:2] == b"\xff\xd8":  # JPEG de verdad
                with open(f"{PICS}/{i}.jpg", "wb") as f:
                    f.write(img)
                return True
        return False

    nuevas, sin = [], []
    with cf.ThreadPoolExecutor(12) as ex:
        for i, ok in zip(falta, ex.map(bajar, falta)):
            (nuevas if ok else sin).append(i)
            if len(nuevas) and len(nuevas) % LOTE == 0 and ok:
                subir(nuevas[-LOTE:])
    resto = len(nuevas) % LOTE
    if resto:
        subir(nuevas[-resto:])
    print(f"Nuevas: {len(nuevas)} · sin imagen en ningún lado: {len(sin)}")
    if sin:
        print("Sin imagen:", " ".join(map(str, sin[:300])))


def subir(lote):
    git("add", "--sparse", *[f"{PICS}/{i}.jpg" for i in lote])
    git("commit", "-q", "-m", f"Imágenes: {len(lote)} cartas")
    git("push", "-q")
    print(f"  subidas {len(lote)}")


if __name__ == "__main__":
    sys.exit(main())
