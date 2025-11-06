import os
import json
import time
import csv
import requests
from collections import OrderedDict

BASE_URL = "https://dadosabertos.camara.leg.br/api/v2"
ARQ_BASE = "http://dadosabertos.camara.leg.br/arquivos"
HEADERS = {'accept': 'application/json'}

OUTPUT_DIR = "dados_coletados_neo4j"  
CSV_DIR    = "csv_neo4j"  

ID_LEGISLATURA = 56
ANO_AMOSTRA = 2022

MAX_RETRIES = 3 
RETRY_DELAY = 2  

def criar_diretorio_saida():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(CSV_DIR, exist_ok=True)
    print(f"Saídas: '{OUTPUT_DIR}' (json opcional) e '{CSV_DIR}' (csv)")

def salvar_json(dados, nome_arquivo):
    caminho = os.path.join(OUTPUT_DIR, nome_arquivo)
    with open(caminho, 'w', encoding='utf-8') as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
    print(f"JSON salvo: {caminho} (Total: {len(dados)} itens)")

def salvar_csv(linhas, cabecalho, nome_arquivo):
    """Escreve CSV com header fixo em CSV_DIR."""
    caminho = os.path.join(CSV_DIR, nome_arquivo)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cabecalho)
        w.writeheader()
        for r in linhas:
            w.writerow({k: r.get(k, "") for k in cabecalho})
    print(f"CSV salvo: {caminho} (linhas: {len(linhas)})")

def fetch_paginated_data(endpoint, params=None):
    """GET com paginação (segue link rel=next) + retentativas 5xx."""
    if params is None:
        params = {}
    todos = []
    params_local = params.copy()
    params_local['itens'] = 100
    params_local['pagina'] = 1
    url = f"{BASE_URL}{endpoint}"

    while url:
        data = None
        for attempt in range(MAX_RETRIES):
            try:
                resp = requests.get(url, headers=HEADERS, params=params_local if params_local else None, timeout=60)
                if resp.status_code >= 500:
                    print(f"[{resp.status_code}] Server Error em {url} — retry {attempt+1}/{MAX_RETRIES}")
                    time.sleep(RETRY_DELAY)
                    continue
                resp.raise_for_status()
                data = resp.json()
                break
            except requests.exceptions.RequestException as e:
                print(f"Erro em {url}: {e}")
                time.sleep(1)
            except json.JSONDecodeError as e:
                print(f"JSON inválido em {url}: {e} | trecho: {resp.text[:120]}...")
                return todos

        if not data or 'dados' not in data or not data['dados']:
            break

        todos.extend(data['dados'])

        next_link = None
        for lk in data.get('links', []):
            if lk.get('rel') == 'next':
                next_link = lk.get('href')
                break
        url = next_link
        params_local = {}
        print(f"{endpoint}: +{len(data['dados'])} | total={len(todos)} | próxima_página={bool(url)}")
        time.sleep(0.4)

    return todos

def fetch_simple_data(endpoint, params=None):
    """GET simples (sem paginação) + retentativas 5xx."""
    if params is None:
        params = {}
    url = f"{BASE_URL}{endpoint}"
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=HEADERS, params=params if params else None, timeout=60)
            if resp.status_code >= 500:
                print(f"[{resp.status_code}] Server Error em {url} — retry {attempt+1}/{MAX_RETRIES}")
                time.sleep(RETRY_DELAY)
                continue
            resp.raise_for_status()
            j = resp.json()
            return j.get('dados', [])
        except requests.exceptions.RequestException as e:
            print(f"Erro em {url}: {e}")
            time.sleep(1)
        except json.JSONDecodeError as e:
            print(f"JSON inválido em {url}: {e}")
            break
    print(f"Falha ao buscar {url} após {MAX_RETRIES} tentativas.")
    return []

def pick(d, *keys, default=None):
    for k in keys:
        if k in d and d[k] not in (None, "", []):
            return d[k]
    return default

def baixar_arquivo_json(caminho_relativo):
    """Baixa arquivo anual JSON do portal de ARQUIVOS (bulk)."""
    url = f"{ARQ_BASE}/{caminho_relativo}"
    resp = requests.get(url, headers=HEADERS, timeout=300)
    resp.raise_for_status()
    j = resp.json()
    return j.get("dados", j)

def coletar_votacoes_e_votos_por_ano(ano: int):
    """Retorna (votacoes, votos, vinc_votacao_proposicao) via ARQUIVOS anuais."""
    votacoes = baixar_arquivo_json(f"votacoes/json/votacoes-{ano}.json")
    votos    = baixar_arquivo_json(f"votacoesVotos/json/votacoesVotos-{ano}.json")
    vinc     = baixar_arquivo_json(f"votacoesProposicoes/json/votacoesProposicoes-{ano}.json")
    return votacoes, votos, vinc

def csv_deputados_partidos_ufs(deputados):
    dep_rows = []
    part_set = OrderedDict()
    uf_set   = OrderedDict()

    for d in deputados:
        dep_rows.append({
            "id": int(d["id"]),
            "nome": d.get("nome", ""),
            "partido_sigla": d.get("siglaPartido", ""),
            "uf_sigla": d.get("siglaUf", "")
        })
        sp = d.get("siglaPartido", "")
        if sp and sp not in part_set:
            part_set[sp] = {"sigla": sp, "nome": ""}
        su = d.get("siglaUf", "")
        if su and su not in uf_set:
            uf_set[su] = {"sigla": su, "nome": ""}

    salvar_csv(dep_rows, ["id","nome","partido_sigla","uf_sigla"], "deputados.csv")
    salvar_csv(list(part_set.values()), ["sigla","nome"], "partidos.csv")
    salvar_csv(list(uf_set.values()), ["sigla","nome"], "uf.csv")

def csv_frentes(frentes):
    rows = []
    for f in frentes:
        rows.append({
            "id": int(f["id"]),
            "nome": f.get("titulo") or f.get("nome") or ""
        })
    salvar_csv(rows, ["id","nome"], "frentes.csv")

def csv_proposicoes(proposicoes, ano):
    rows = []
    for p in proposicoes:
        titulo = ""
        if p.get("siglaTipo") and p.get("ano"):
            num = (str(p.get("numero", "")).strip() or "").replace(".0","")
            titulo = f'{p.get("siglaTipo")} {num}/{p.get("ano")}'
        else:
            titulo = (p.get("ementa","") or "")[:80]
        rows.append({
            "id": int(p.get("id")),
            "titulo": titulo,
            "ementa": p.get("ementa","")
        })
    salvar_csv(rows, ["id","titulo","ementa"], f"proposicoes-{ano}.csv")

def csv_votacoes(votacoes, ano):
    rows = []
    ids_seen = set()
    for v in votacoes:
        idv = pick(v, "idVotacao", "id")
        if not idv or idv in ids_seen:
            continue
        ids_seen.add(idv)
        rows.append({
            "id": str(idv),
            "data": pick(v, "data", "dataHora") or "",
            "descricao": pick(v, "descricao", "descricaoVotacao") or "",
            "aprovada": pick(v, "aprovacao", "aprovada", "resultado") or ""
        })
    salvar_csv(rows, ["id","data","descricao","aprovada"], f"votacoes-{ano}.csv")

def csv_votos(votos, ano):
    rows = []
    for r in votos:
        idv = pick(r, "idVotacao", "votacaoId")
        dep = pick(r, "idDeputado")
        if (not dep) and isinstance(r.get("deputado_"), dict):
            dep = pick(r["deputado_"], "id")
        if idv and dep:
            rows.append({
                "idVotacao": str(idv),
                "idDeputado": int(dep),
                "voto": pick(r, "tipoVoto", "voto") or ""
            })
    salvar_csv(rows, ["idVotacao","idDeputado","voto"], f"votacoesVotos-{ano}.csv")

def csv_frentes_membros(membros):
    rows = []
    for m in membros:
        if "idFrente" in m and "idDeputado" in m:
            rows.append({
                "idFrente": int(m["idFrente"]),
                "idDeputado": int(m["idDeputado"])
            })
    salvar_csv(rows, ["idFrente","idDeputado"], "frentesDeputados.csv")