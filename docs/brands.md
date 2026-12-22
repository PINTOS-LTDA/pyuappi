# Marcas

Use `client.brands` dentro do [contexto do cliente](../README.md#primeiro-uso). As três consultas usam duas rotas de leitura.

| Método | Caminho GET | Operação | Sucesso | Chamadas/min |
| --- | --- | --- | --- | ---: |
| `list(offset=0, limit=100)` | `/v2/brands` | `brands.list` | 200 | 120 |
| `get_by_id(brand_id)`, `get_by_code(code)` | `/v2/brands/{idMarca}` | `brands.lookup` | 200 | 60 |

## Consultar

Passe um inteiro positivo para o ID e texto para o código. O cliente preserva zeros à esquerda. As duas formas de consulta individual compartilham a mesma cota.

```python
pagina = await client.brands.list(limit=20)
por_id = await client.brands.get_by_id(12)
por_codigo = await client.brands.get_by_code("0012")
```

## Modelos tipados

O pacote inclui `py.typed`. Os modelos são `TypedDict` e preservam os dicionários da [API v2, seção Marcas](https://developers.uappi.com.br/docs/uappi/api/v2). O editor pode inferir os tipos das consultas sem anotações adicionais.

```python
from pyuappi import Brand, BrandPage, PaginationInfo, UappiClient


async def primeira_pagina(client: UappiClient) -> list[Brand]:
    pagina: BrandPage = await client.brands.list()
    info: PaginationInfo = pagina["info"]
    print(info["total"])
    return [marca for marca in pagina["marcas"] if marca["ativo"]]
```

`get_by_id` e `get_by_code` retornam `Brand`. O campo `dataCadastro` continua sendo uma string. Os exemplos omitem `canaisVenda` e `info.filtros`, então use `.get()` para esses campos. O cliente preserva campos extras. A tipagem é estática. Em execução, o adaptador verifica a estrutura da página e dos objetos, sem validar cada atributo individualmente.

## Paginação

Cada leitura retorna um dicionário com os campos originais da API. O cliente envia `offset` e `limit` mesmo quando você usa os padrões 0 e 100. Use um deslocamento inteiro a partir de zero e um limite entre 1 e 100. O exemplo percorre as páginas dentro do contexto do cliente.

```python
offset = 0
while True:
    pagina = await client.brands.list(offset=offset, limit=100)
    marcas = pagina["marcas"]
    for marca in marcas:
        print(marca["nome"])
    if not marcas or not pagina["info"].get("next"):
        break
    offset += len(marcas)
```

## Erros

Parâmetros inválidos geram `ValueError` antes da autenticação. Um 404 na consulta individual gera `BrandNotFoundError`. Na listagem, gera `APIError`. Para identificar a falha, consulte `operation`, `status` e `request_id` na [exceção](../README.md#erros). As falhas de autenticação mantêm a operação `auth`.

## Migração

As chamadas de `client.brands` permanecem iguais. Para adaptar integrações que usam os nomes internos anteriores, faça as seguintes substituições.

| Uso anterior | Uso atual |
| --- | --- |
| `operation` igual a `list` ou `lookup` | `brands.list` ou `brands.lookup`, inclusive nos filtros de logs |
| Importar `Brand`, `BrandPage` e `PaginationInfo` de `pyuappi.domain` | Importar os três de `pyuappi` |
| Injetar `BrandReader` com `Brands(reader=...)` | Importar `BrandGateway` de `pyuappi.brands` e usar `Brands(gateway=...)` |
| Implementar `page(offset, limit)` e `lookup(identifier)` | Implementar `execute` assíncrono com as chamadas `execute("list", params={"offset": offset, "limit": limit})` e `execute("lookup", identifier)` |
| Adaptador `UappiBrandReader` | `UappiBrands`, conectado automaticamente por `UappiClient` |
