"""Avalia com a IA os lotes que ainda não têm avaliação e grava public/data/avaliacoes.json.
Variáveis: ANTHROPIC_API_KEY (obrigatória), MAX_LOTES (padrão 120 por execução), THREADS (padrão 4)."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

RAIZ = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RAIZ, "api"))
import anthropic  # noqa: E402
from _ia import avaliar  # noqa: E402

LOTS = os.path.join(RAIZ, "public", "data", "lots.json")
AVAL = os.path.join(RAIZ, "public", "data", "avaliacoes.json")


def main():
    lots = json.load(open(LOTS))["lots"]
    try:
        av = json.load(open(AVAL))
    except (FileNotFoundError, ValueError):
        av = {}
    ativos = {l["id"] for l in lots}
    av = {k: v for k, v in av.items() if k in ativos}  # descarta lotes que saíram
    prio = lambda l: (l["tipo"] == "Outros" or l["cond"] == "Sucata", not l["lances"], l["id"])
    fila = sorted([l for l in lots if l["id"] not in av], key=prio)[: int(os.environ.get("MAX_LOTES", "120"))]
    print(f"{len(av)} já avaliados, avaliando {len(fila)} agora", flush=True)

    def um(l):
        a = avaliar(l)
        a["_em"] = int(time.time())
        return l["id"], a

    feitos = parou = 0
    with ThreadPoolExecutor(int(os.environ.get("THREADS", "4"))) as ex:
        futs = [ex.submit(um, l) for l in fila]
        for f in as_completed(futs):
            try:
                k, a = f.result()
                av[k] = a; feitos += 1
                print("ok", k, a.get("fipe"), flush=True)
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as e:
                print("chave da API inválida:", e, file=sys.stderr); parou = 1
                for x in futs: x.cancel()
            except Exception as e:
                print("falhou:", e, file=sys.stderr)
            if feitos and feitos % 10 == 0:
                json.dump(av, open(AVAL, "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(av, open(AVAL, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"pronto: {feitos} novas, {len(av)} no total")
    sys.exit(parou)


if __name__ == "__main__":
    main()
