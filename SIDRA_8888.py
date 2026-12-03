from pathlib import Path
import time
import pandas as pd
import requests
import sidrapy

TABELA = '8888'
UF_CODIGO = '29'  # Bahia
CLASSIFICACOES = {'544': 'all'}  # C544 = seções e atividades industriais
TAMANHO_LOTE = 24  # Períodos (meses) por pedido para evitar limites da API
PASTA_SAIDA = Path('saida')

# None = mantém todas as colunas. Para reduzir o tamanho do arquivo,
# use uma lista, por exemplo: ['D1N', 'D2N', 'D3N', 'D4N', 'V']
COLUNAS_UTEIS = None

BASE_API = 'https://servicodados.ibge.gov.br/api/v3/agregados'

# Símbolos que o SIDRA usa para dado ausente, sigiloso ou não aplicável
SIMBOLOS_AUSENTES = {'-', '..', '...', 'X', ''}


def obter_variaveis() -> list[str]:
    """Obtém os códigos de todas as variáveis da tabela."""
    resp = requests.get(f'{BASE_API}/{TABELA}/metadados', timeout=30)
    resp.raise_for_status()
    variaveis = resp.json().get('variaveis', [])
    for v in variaveis:
        print(f"  Variável {v['id']}: {v['nome']}")
    return [str(v['id']) for v in variaveis]


def obter_periodos() -> list[str]:
    """Obtém todos os períodos disponíveis na tabela."""
    resp = requests.get(f'{BASE_API}/{TABELA}/periodos', timeout=30)
    resp.raise_for_status()
    return [str(p['id']) for p in resp.json()]


def _converter_um_valor(x):
    """Converte uma string do SIDRA em float, sem perder a vírgula decimal."""
    if x is None:
        return None
    s = str(x).strip()
    if s in SIMBOLOS_AUSENTES:
        return None

    tem_ponto = '.' in s
    tem_virgula = ',' in s

    if tem_ponto and tem_virgula:
        # Padrão BR: 1.234,56 -> ponto é milhar, vírgula é decimal
        s = s.replace('.', '').replace(',', '.')
    elif tem_virgula:
        # Só vírgula: 97,70971 -> decimal
        s = s.replace(',', '.')
    # Só ponto (ou nenhum): padrão da API, já é decimal. Não mexe.

    try:
        return float(s)
    except ValueError:
        return None


def converter_valor(serie: pd.Series) -> pd.Series:
    return serie.map(_converter_um_valor).astype('float64')


def baixar_serie_completa() -> pd.DataFrame:
    print('Variáveis encontradas:')
    variaveis = obter_variaveis()
    variaveis_str = ','.join(variaveis)

    periodos = obter_periodos()
    print(f'Total de períodos encontrados: {len(periodos)}')

    partes = []
    for i in range(0, len(periodos), TAMANHO_LOTE):
        lote = periodos[i : i + TAMANHO_LOTE]
        periodo_str = ','.join(lote)
        print(f'A transferir {lote[0]} até {lote[-1]}...')

        dados = sidrapy.get_table(
            table_code=TABELA,
            territorial_level='3',
            ibge_territorial_code=UF_CODIGO,
            variable=variaveis_str,
            period=periodo_str,
            classifications=CLASSIFICACOES,
            header='n',
            format='list',
        )

        if dados:
            partes.append(pd.DataFrame(dados))

        time.sleep(0.5)

    df = pd.concat(partes, ignore_index=True)

    if 'V' in df.columns:
        bruto = df['V'].copy()
        print('Amostra dos valores brutos de V:', bruto.head(5).tolist())

        df['V'] = converter_valor(df['V'])

        # Checagem: quantos valores viraram NaN além dos símbolos de ausência?
        ausentes_legitimos = bruto.astype(str).str.strip().isin(SIMBOLOS_AUSENTES).sum()
        perdidos = df['V'].isna().sum() - ausentes_legitimos
        print(f'V convertido. NaN totais: {df["V"].isna().sum()} '
              f'(ausentes legítimos: {ausentes_legitimos}, possíveis perdas: {perdidos})')

    if COLUNAS_UTEIS:
        df = df[[c for c in COLUNAS_UTEIS if c in df.columns]]

    return df


def exportar_arquivos(df: pd.DataFrame, pasta: Path, prefixo: str) -> None:
    """Exporta o DataFrame para XLSX, CSV, JSON e TSV."""
    pasta.mkdir(parents=True, exist_ok=True)

    arq_xlsx = pasta / f'{prefixo}.xlsx'
    arq_csv = pasta / f'{prefixo}.csv'
    arq_json = pasta / f'{prefixo}.json'
    arq_tsv = pasta / f'{prefixo}.tsv'

    # XLSX guarda número como número: não depende de separador regional
    df.to_excel(arq_xlsx, index=False, sheet_name=f'Bahia_{TABELA}')

    # CSV/TSV no formato do Excel em português: vírgula decimal
    # (CSV usa ';' como separador de campo para não conflitar com a vírgula)
    df.to_csv(arq_csv, index=False, sep=';', decimal=',', encoding='utf-8-sig')
    df.to_csv(arq_tsv, index=False, sep='\t', decimal=',', encoding='utf-8-sig')

    # JSON segue o padrão do formato: ponto decimal
    df.to_json(arq_json, orient='records', force_ascii=False, indent=2)

    print(f'Ficheiros gerados com sucesso em {pasta.resolve()}:')
    for arq in (arq_xlsx, arq_csv, arq_json, arq_tsv):
        print(f'  - {arq.name}')


if __name__ == '__main__':
    df_historico = baixar_serie_completa()
    print(df_historico.columns.tolist())
    print(df_historico['V'].describe())
    prefixo = f'SIDRA_bahia_{TABELA}_serie_completa'
    exportar_arquivos(df_historico, PASTA_SAIDA, prefixo)
