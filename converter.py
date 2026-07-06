import unicodedata

import pandas as pd

from shopify import criar_produto_shopify, COLUNAS_SHOPIFY


def _sem_acentos(texto):
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper()


def carregar_mapa_precos(precos_arquivo):
    """
    Lê uma planilha .xlsx (caminho ou file-like) com colunas "Codigo" e uma
    coluna de preço reconhecível pelo nome (contendo "PVL"). Retorna um dict
    {Codigo: preco_brl}.
    """
    tabela = pd.read_excel(precos_arquivo, dtype={"Codigo": str})

    coluna_preco = next(
        (c for c in tabela.columns if "PVL" in _sem_acentos(str(c))), None
    )
    if coluna_preco is None:
        raise ValueError(
            "Planilha de preços não tem coluna reconhecível (esperado nome com 'PVL')."
        )

    tabela = tabela.dropna(subset=["Codigo", coluna_preco]).drop_duplicates(subset=["Codigo"])
    return dict(zip(tabela["Codigo"], tabela[coluna_preco]))


def gerar_csv_shopify(
    caracteristicas_arquivo,
    imagens_arquivo,
    precos_arquivo=None,
    divisor=5.0,
    markup_percent=20.0,
    progress_cb=None,
):
    """
    Monta o DataFrame final no formato de importação da Shopify.

    caracteristicas_arquivo / imagens_arquivo: caminho ou file-like (CSV, ';').
    precos_arquivo: caminho ou file-like (.xlsx) opcional com preços reajustados.
    divisor / markup_percent: regra de conversão BRL -> USD:
        USD = (BRL / divisor) * (1 + markup_percent / 100)
    progress_cb: função opcional chamada com (processados, total) a cada produto.
    """

    margem = 1 + (markup_percent / 100)

    df = pd.read_csv(caracteristicas_arquivo, sep=";", encoding="utf-8", dtype=str)
    df_imagens = pd.read_csv(imagens_arquivo, sep=";", encoding="utf-8", dtype=str)

    mapa_precos = carregar_mapa_precos(precos_arquivo) if precos_arquivo is not None else {}

    df_imagens["Ordem"] = pd.to_numeric(df_imagens["Ordem"], errors="coerce").fillna(0)
    df_imagens = df_imagens.sort_values(["Codigo", "Ordem"])

    imagens_por_produto = (
        df_imagens.groupby("Codigo")["Imagem"]
        .apply(lambda urls: [u for u in urls if isinstance(u, str) and u.strip()])
        .to_dict()
    )

    produtos_agrupados = df.groupby("Codigo Pai")
    total = len(produtos_agrupados)

    linhas_saida = []
    erros = []

    for i, (codigo_pai, grupo) in enumerate(produtos_agrupados, start=1):
        try:
            imagens = imagens_por_produto.get(codigo_pai, [])
            linhas = criar_produto_shopify(
                codigo_pai, grupo, imagens, mapa_precos, divisor=divisor, margem=margem
            )
            linhas_saida.extend(linhas)
        except Exception as e:
            erros.append(f"{codigo_pai}: {e}")
        if progress_cb:
            progress_cb(i, total)

    df_saida = pd.DataFrame(linhas_saida)
    df_saida = df_saida.reindex(columns=COLUNAS_SHOPIFY, fill_value="")

    return df_saida, erros
