from coleta_utils import (
    criar_diretorio_saida, salvar_json, fetch_paginated_data,
    ID_LEGISLATURA, ANO_AMOSTRA,
    csv_deputados_partidos_ufs, csv_frentes, csv_proposicoes
)

def main_basicos():
    criar_diretorio_saida()

    print("\n--- 1) Deputados ---")
    params_deputados = {'idLegislatura': ID_LEGISLATURA, 'ordem': 'ASC', 'ordenarPor': 'nome'}
    deputados = fetch_paginated_data("/deputados", params=params_deputados)
    salvar_json(deputados, f"deputados_leg{ID_LEGISLATURA}.json")
    csv_deputados_partidos_ufs(deputados)

    print(f"\n--- 2) Proposições (ano={ANO_AMOSTRA}, tipo=PL) ---")
    params_prop = {'ano': ANO_AMOSTRA, 'siglaTipo': 'PL', 'ordem': 'ASC'}
    proposicoes = fetch_paginated_data("/proposicoes", params=params_prop)
    salvar_json(proposicoes, f"proposicoes_{ANO_AMOSTRA}.json")
    csv_proposicoes(proposicoes, ANO_AMOSTRA)

    print("\n--- 3) Frentes Parlamentares ---")
    frentes = fetch_paginated_data("/frentes")
    salvar_json(frentes, "frentes.json")
    csv_frentes(frentes)

    print("\n✔ Passo 1 concluído. Rode agora: coleta_relacionamentos.py")

if __name__ == "__main__":
    main_basicos()