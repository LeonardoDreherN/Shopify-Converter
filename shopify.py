import re
import pandas as pd

from translator import traduzir

# Regra de conversão de preço: BRL -> USD com margem.
TAXA_CONVERSAO_USD = 5.0
MARGEM_VENDA = 1.20

# Colunas no formato padrão de importação de produtos da Shopify.
COLUNAS_SHOPIFY = [
    "Handle", "Title", "Body (HTML)", "Vendor", "Product Category", "Type", "Tags", "Published",
    "Option1 Name", "Option1 Value", "Option2 Name", "Option2 Value", "Option3 Name", "Option3 Value",
    "Variant SKU", "Variant Grams", "Variant Inventory Tracker", "Variant Inventory Qty",
    "Variant Inventory Policy", "Variant Fulfillment Service",
    "Variant Price", "Variant Compare At Price", "Variant Requires Shipping", "Variant Taxable",
    "Variant Barcode", "Image Src", "Image Position", "Image Alt Text", "Gift Card",
    "SEO Title", "SEO Description", "Variant Image", "Variant Weight Unit", "Variant Tax Code",
    "Cost per item", "Status",
]


def _txt(valor):
    """Converte valor do CSV de origem em string limpa (trata NaN)."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    texto = str(valor).strip()
    if texto.lower() == "nan":
        return ""
    return texto


def _numero_br(valor):
    """Converte número no formato BR ('279,9') para string decimal ('279.9')."""
    texto = _txt(valor)
    if texto == "":
        return ""
    texto = texto.replace(".", "").replace(",", ".")
    try:
        return f"{float(texto):.2f}"
    except ValueError:
        return ""


def _brl_para_usd(valor_brl, divisor=TAXA_CONVERSAO_USD, margem=MARGEM_VENDA):
    """Converte um valor em BRL (float ou string BR) para USD aplicando a margem de venda."""
    if valor_brl is None or (isinstance(valor_brl, float) and pd.isna(valor_brl)):
        return ""
    if isinstance(valor_brl, str):
        texto = valor_brl.strip().replace(".", "").replace(",", ".")
        if texto == "":
            return ""
        try:
            valor_brl = float(texto)
        except ValueError:
            return ""
    return f"{(valor_brl / divisor) * margem:.2f}"


def _kg_para_gramas(valor):
    """Converte peso em Kg (formato BR) para gramas (inteiro)."""
    texto = _txt(valor)
    if texto == "":
        return ""
    texto = texto.replace(".", "").replace(",", ".")
    try:
        return str(int(round(float(texto) * 1000)))
    except ValueError:
        return ""


def slugify_handle(codigo_pai):
    """Gera um Handle Shopify (minúsculo, apenas letras/números/hífen) a partir do Código Pai."""
    texto = _txt(codigo_pai).lower()
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto


def criar_produto_shopify(codigo_pai, grupo, imagens, mapa_precos=None,
                           divisor=TAXA_CONVERSAO_USD, margem=MARGEM_VENDA):
    """
    Gera as linhas Shopify (produto + variantes + imagens extras) para um
    Código Pai, unindo as variantes (tamanhos) do mesmo produto e as imagens
    vinculadas a ele.

    grupo: DataFrame com as linhas (variantes) desse Código Pai.
    imagens: lista de URLs de imagem (já ordenadas) desse Código Pai.
    mapa_precos: dict opcional {Codigo (SKU): preco BRL} para sobrescrever o
        "Preco Venda" do arquivo de características (ex.: reajuste de preços).
    divisor / margem: regra de conversão BRL -> USD, USD = (BRL / divisor) * margem.
    """

    mapa_precos = mapa_precos or {}

    linhas = []

    primeiro = grupo.iloc[0]

    handle = slugify_handle(codigo_pai)

    titulo_pt = _txt(primeiro.get("Titulo")) or _txt(primeiro.get("Nome"))
    descricao_pt = _txt(primeiro.get("Descricao"))
    meta_descricao_pt = _txt(primeiro.get("Meta Description"))

    titulo = traduzir(titulo_pt)
    descricao = traduzir(descricao_pt)
    meta_descricao = traduzir(meta_descricao_pt)

    marca = _txt(primeiro.get("Marca"))

    categoria = _txt(primeiro.get("Categoria Principal"))
    categoria = re.sub(r"^\s*\d+_[^>]*>\s*", "", categoria).strip()

    tags = _txt(primeiro.get("Palavra Chave"))

    ativo = _txt(primeiro.get("Ativo"))
    publicado = "FALSE" if ativo == "0" else "TRUE"
    status = "active" if ativo != "0" else "draft"

    imagens = [img for img in (imagens or []) if img]

    primeira_linha = True

    for _, row in grupo.iterrows():

        sku = _txt(row.get("Codigo"))
        preco_brl = mapa_precos.get(sku, row.get("Preco Venda"))
        preco_venda = _brl_para_usd(preco_brl, divisor, margem)

        estoque_fisico = _txt(row.get("Estoque Fisico")) or "0"
        estoque_virtual = _txt(row.get("Estoque Virtual")) or "0"
        try:
            estoque_total = str(int(float(estoque_fisico)) + int(float(estoque_virtual)))
        except ValueError:
            estoque_total = estoque_fisico or "0"

        linha = {
            "Handle": handle,
            "Title": titulo if primeira_linha else "",
            "Body (HTML)": descricao if primeira_linha else "",
            "Vendor": marca if primeira_linha else "",
            "Product Category": "",
            "Type": categoria if primeira_linha else "",
            "Tags": tags if primeira_linha else "",
            "Published": publicado if primeira_linha else "",

            "Option1 Name": "Tamanho",
            "Option1 Value": _txt(row.get("Valor Derivacao Principal")),
            "Option2 Name": "",
            "Option2 Value": "",
            "Option3 Name": "",
            "Option3 Value": "",

            "Variant SKU": _txt(row.get("Codigo")),
            "Variant Grams": _kg_para_gramas(row.get("Peso (Kg)")),
            "Variant Inventory Tracker": "shopify",
            "Variant Inventory Qty": estoque_total,
            "Variant Inventory Policy": "deny",
            "Variant Fulfillment Service": "manual",

            "Variant Price": preco_venda,
            "Variant Compare At Price": "",
            "Variant Requires Shipping": "TRUE",
            "Variant Taxable": "TRUE",
            "Variant Barcode": "",

            "Image Src": imagens[0] if primeira_linha and imagens else "",
            "Image Position": "1" if primeira_linha and imagens else "",
            "Image Alt Text": titulo if primeira_linha and imagens else "",
            "Gift Card": "FALSE",

            "SEO Title": titulo if primeira_linha else "",
            "SEO Description": meta_descricao if primeira_linha else "",

            "Variant Image": "",
            "Variant Weight Unit": "kg",
            "Variant Tax Code": "",
            "Cost per item": _numero_br(row.get("Custo Medio")),
            "Status": status if primeira_linha else "",
        }

        linhas.append(linha)
        primeira_linha = False

    # linhas extras só com as demais imagens do produto (a 1ª já foi usada acima)
    for posicao, url in enumerate(imagens[1:], start=2):
        linhas.append({
            "Handle": handle,
            "Image Src": url,
            "Image Position": str(posicao),
        })

    return linhas
