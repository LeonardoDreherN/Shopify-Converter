import glob
import sys
import unicodedata

from tqdm import tqdm

from converter import gerar_csv_shopify

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

print("======================================")
print("SHOPIFY CONVERTER - EXPORTA DIGITAL")
print("======================================\n")


def _sem_acentos(texto):
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper()


def _encontrar_arquivo(pasta, palavra_chave):
    candidatos = [
        f for f in glob.glob(f"{pasta}/*.csv")
        if palavra_chave in _sem_acentos(f)
    ]
    if not candidatos:
        raise FileNotFoundError(
            f"Nenhum arquivo CSV com '{palavra_chave}' encontrado em '{pasta}/'."
        )
    if len(candidatos) > 1:
        raise FileNotFoundError(
            f"Mais de um arquivo CSV com '{palavra_chave}' encontrado em '{pasta}/': {candidatos}"
        )
    return candidatos[0]


CARACTERISTICAS_FILE = _encontrar_arquivo("input", "CARACTER")
IMAGENS_FILE = _encontrar_arquivo("input", "MIDIA")
PRECOS_FILE = next(iter(glob.glob("input/*.xlsx")), None)
OUTPUT_FILE = "output/shopify_export.csv"

print(f"📄 Características: {CARACTERISTICAS_FILE}")
print(f"📄 Imagens: {IMAGENS_FILE}")
if PRECOS_FILE:
    print(f"📄 Planilha de preços: {PRECOS_FILE}")

barra = tqdm(total=None)


def _progresso(feitos, total):
    if barra.total is None:
        barra.total = total
        barra.refresh()
    barra.n = feitos
    barra.refresh()


print("\n🌐 Traduzindo e montando produtos (PT -> EN)...")

df_saida, erros = gerar_csv_shopify(
    CARACTERISTICAS_FILE,
    IMAGENS_FILE,
    PRECOS_FILE,
    divisor=5.0,
    markup_percent=20.0,
    progress_cb=_progresso,
)
barra.close()

for erro in erros:
    print(f"❌ Erro no produto {erro}")

df_saida.to_csv(OUTPUT_FILE, index=False, sep=",", encoding="utf-8")

print(f"\n✅ Produtos únicos: {df_saida['Handle'].nunique()}")
print(f"✅ Exportação finalizada: {OUTPUT_FILE}")
print(f"✅ Linhas geradas (variantes + imagens extras): {len(df_saida)}")
