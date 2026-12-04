# -*- coding: utf-8 -*-
"""Baixa imóveis e corretores da API Jetimob e gera docs/dados.js (só campos públicos).
Uso: python sincronizar.py   (lê as chaves de .env nesta pasta)"""
import json, pathlib, urllib.request, time, sys
from concurrent.futures import ThreadPoolExecutor

BASE = pathlib.Path(__file__).parent
import os
ENV = {}
if (BASE / ".env").exists():
    ENV = dict(l.split("=", 1) for l in (BASE / ".env").read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#"))
KEY = (os.environ.get("JETIMOB_WEBSERVICE_KEY") or ENV.get("JETIMOB_WEBSERVICE_KEY", "")).strip()
if not KEY: sys.exit("Falta a chave JETIMOB_WEBSERVICE_KEY (.env ou variável de ambiente)")
API = f"https://api.jetimob.com/webservice/{KEY}"
PAGE = 100
WORKERS = 8

def get(url, tries=4):
    for t in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if t == tries - 1: raise
            time.sleep(5 * (t + 1))

def vis(x, campo):
    return x.get(campo) if x.get(campo + "_visivel", True) else None

def limpa(x):
    """Só o que o site já mostra ao público. Nada de proprietários, observações, endereço oculto."""
    imgs = x.get("imagens") or []
    return {
        "id": x.get("id_imovel"), "cod": x.get("codigo"), "titulo": x.get("titulo_anuncio"),
        "tipo": x.get("subtipo") or x.get("tipo"), "contrato": x.get("contrato"), "status": x.get("status"),
        "bairro": vis(x, "endereco_bairro"), "cidade": vis(x, "endereco_cidade"),
        "venda": vis(x, "valor_venda"), "aluguel": vis(x, "valor_locacao"),
        "condominio": vis(x, "valor_condominio"),
        "dorm": x.get("dormitorios"), "suites": x.get("suites"), "banh": x.get("banheiros"), "vagas": x.get("garagens"),
        "area": x.get("area_privativa") or x.get("area_util") or x.get("area_total"),
        "foto": (imgs[0].get("link_thumb") or imgs[0].get("link")) if imgs else None,
        "corretor": x.get("id_corretor"), "destaque": bool(x.get("destaque")),
        "atualizado": x.get("data_atualizacao") or x.get("updated_at"),
    }

def main():
    t0 = time.time()
    cor = get(f"{API}/corretores")
    corretores = {c["id"]: {"nome": " ".join(c["nome"].split("(")[0].split()), "foto": c.get("avatar"),
                            "creci": c.get("creci"), "cargo": c.get("cargo")} for c in cor}
    p1 = get(f"{API}/imoveis?v=6&page=1&pageSize={PAGE}")
    total_pages = p1["totalPages"]
    print(f"{p1['total']} imóveis em {total_pages} páginas", flush=True)
    paginas = {1: p1["data"]}
    def baixa(n):
        d = get(f"{API}/imoveis?v=6&page={n}&pageSize={PAGE}")["data"]
        print(f"  página {n}/{total_pages} ({len(d)})", flush=True)
        return n, d
    with ThreadPoolExecutor(WORKERS) as ex:
        for n, d in ex.map(baixa, range(2, total_pages + 1)):
            paginas[n] = d
    vistos, imoveis = set(), []
    for n in sorted(paginas):
        for x in paginas[n]:
            if x.get("id_imovel") in vistos: continue
            vistos.add(x.get("id_imovel")); imoveis.append(limpa(x))
    usados = {i["corretor"] for i in imoveis}
    out = {"gerado": time.strftime("%d/%m/%Y %H:%M"), "corretores": {k: v for k, v in corretores.items() if k in usados},
           "imoveis": imoveis}
    (BASE / "docs").mkdir(exist_ok=True)
    (BASE / "docs" / "dados.js").write_text("window.DADOS=" + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")
    print(f"OK: {len(imoveis)} imóveis, {len(out['corretores'])} corretores, {time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    main()
