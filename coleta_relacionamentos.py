from coleta_utils import (
    criar_diretorio_saida, OUTPUT_DIR, ANO_AMOSTRA, fetch_simple_data,
    coletar_votacoes_e_votos_por_ano, salvar_json,
    csv_votacoes, csv_votos, csv_frentes_membros
)
import os, json

def _pick(d: dict, *keys):
    for k in keys:
        if k in d and d[k] not in (None, "", []):
            return d[k]
    return None

def carregar_dados_base():
    print("Carregando dados-base do Passo 1...")
    try:
        with open(os.path.join(OUTPUT_DIR, f"proposicoes_{ANO_AMOSTRA}.json"), 'r', encoding='utf-8') as f:
            proposicoes = json.load(f)
        with open(os.path.join(OUTPUT_DIR, "frentes.json"), 'r', encoding='utf-8') as f:
            frentes = json.load(f)
        return proposicoes, frentes
    except Exception as e:
        print("Erro carregando arquivos do passo 1:", e)
        return None, None

def main_relacionamentos():
    criar_diretorio_saida()
    proposicoes, frentes = carregar_dados_base()
    if proposicoes is None or frentes is None:
        return

    frentes_amostra = frentes[:20]

    print(f"\n--- 4) Votações/Votos via ARQUIVOS ({ANO_AMOSTRA}) ---")
    votacoes_raw, votos_raw, vinc_raw = coletar_votacoes_e_votos_por_ano(ANO_AMOSTRA)

    salvar_json(votacoes_raw, f"_raw_votacoes_{ANO_AMOSTRA}.json")
    salvar_json(votos_raw,    f"_raw_votos_{ANO_AMOSTRA}.json")

    csv_votacoes(votacoes_raw, ANO_AMOSTRA)
    csv_votos(votos_raw, ANO_AMOSTRA)

    print(f"\n--- 5) Membros de Frentes (amostra={len(frentes_amostra)}) ---")
    links_frente_membro = []
    for i, fr in enumerate(frentes_amostra, start=1):
        fid = fr['id']
        membros = fetch_simple_data(f"/frentes/{fid}/membros")
        for m in membros:
            dep_id = _pick(m, "idDeputado", "id")
            if dep_id:
                links_frente_membro.append({"idFrente": fid, "idDeputado": dep_id})
        if i % 5 == 0:
            print(f"  ... {i}/{len(frentes_amostra)} frentes processadas")

    salvar_json(links_frente_membro, "_raw_frentes_membros_amostra.json")
    csv_frentes_membros(links_frente_membro)

    print("\n✔ Passo 2 concluído. CSVs prontos em 'csv_neo4j'.")

if __name__ == "__main__":
    main_relacionamentos()