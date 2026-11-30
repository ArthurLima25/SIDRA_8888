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
    df['V'] = pd.to_numeric(df['V'], errors='coerce')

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

  df.to_excel(arq_xlsx, index=False, sheet_name=f'Bahia_{TABELA}')
  df.to_csv(arq_csv, index=False, sep=',', decimal='.', encoding='utf-8-sig')
  df.to_json(arq_json, orient='records', force_ascii=False, indent=2)
  df.to_csv(arq_tsv, sep='\t', index=False, encoding='utf-8-sig')

  print(f'Ficheiros gerados com sucesso em {pasta.resolve()}:')
  for arq in (arq_xlsx, arq_csv, arq_json, arq_tsv):
    print(f'  - {arq.name}')


if __name__ == '__main__':
  df_historico = baixar_serie_completa()
  print(df_historico.columns.tolist())
  prefixo = f'SIDRA_bahia_{TABELA}_serie_completa'
  exportar_arquivos(df_historico, PASTA_SAIDA, prefixo)
