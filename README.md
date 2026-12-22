# pyuappi

Cliente assíncrono para a [API Uappi v2](https://developers.uappi.com.br/docs/uappi/api/v2).
Requer Python 3.11 ou superior. A biblioteca cobre autenticação, leitura de marcas, as 3 rotas de [Armazéns](docs/warehouses.md), as 3 rotas de [Mídias](docs/media.md), as 6 rotas de [Categorias](docs/categories.md), as 15 rotas de [Pedidos](docs/orders.md) e as 26 rotas de [Produtos](https://developers.uappi.com.br/docs/uappi/api/v2#products).

## Instalação

```sh
uv add "https://github.com/PINTOS-LTDA/pyuappi.git" --tag v0.5.0
```

## Primeiro uso

Configure as variáveis de ambiente no projeto consumidor. Use a raiz HTTPS da API da loja, por exemplo `https://loja.exemplo.com.br/api/`, sem o sufixo `v2`. Forneça as chaves pelo gerenciador de segredos da aplicação. Não as grave no repositório.

```python
import asyncio
import os

from pyuappi import UappiClient


async def main():
    async with UappiClient(
        base_url=os.environ["UAPPI_BASE_URL"],
        api_key=os.environ["UAPPI_API_KEY"],
        secret_key=os.environ["UAPPI_SECRET_KEY"],
        timeout=90,
    ) as client:
        pagina = await client.brands.list(offset=0, limit=100)
        for marca in pagina["marcas"]:
            print(marca["nome"])

        # Ajuste os identificadores para os de sua loja.
        por_id, por_codigo = await asyncio.gather(
            client.brands.get_by_id(123),
            client.brands.get_by_code("0012"),
        )
        print(por_id["nome"], por_codigo["nome"])


asyncio.run(main())
```

Em aplicações com um loop de eventos ativo, use `await` diretamente. Mantenha uma instância por par de credenciais e compartilhe-a entre as tarefas. Se não usar `async with`, aguarde as operações e chame `await client.aclose()` no encerramento.

### Modelos tipados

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

### Paginação

Cada leitura retorna um dicionário com os campos originais da API. O cliente envia `offset` e `limit` mesmo quando você usa os padrões 0 e 100. Para percorrer as páginas dentro do contexto do cliente:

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

## Armazéns

```python
pagina = await client.warehouses.list(codigo="0001|0002")
armazem = await client.warehouses.get_by_id(7)
```

O [guia de Armazéns](docs/warehouses.md) detalha os filtros, o cadastro e a escolha do armazém principal.

## Categorias

```python
pagina = await client.categories.list(limit=20)
categoria = await client.categories.get_by_code("001")
```

O [guia de Categorias](docs/categories.md) mostra como consultar, criar e atualizar categorias individualmente e em lote.

## Produtos

O mesmo cliente atende marcas e produtos. IDs são inteiros e SKUs são strings, inclusive quando contêm apenas números.

```python
produto = await client.products.get_by_sku("0012")
pagina = await client.products.list(sku=["0012", "A-01"], limit=20)
```

Consulte o [guia de Produtos](docs/products.md) para as 26 rotas, os limites por operação, as gravações em lote e a confirmação de filas.

## Mídias

Use o ID ou SKU do produto para cadastrar imagens. Cada item aceita uma URL ou conteúdo em Base64.

```python
imagens = await client.media.create("0012", [
    {"tipo": "imagem", "url": "https://loja.exemplo.com.br/frente.jpg"},
])
```

O [guia de Mídias](docs/media.md) mostra como atualizar e excluir imagens pelo ID da mídia e explica os limites de cada operação.

## Pedidos

Use o número de pedido como texto para preservar zeros à esquerda e sufixos de subpedidos.

```python
pagina = await client.orders.list(status=[1, 3], limit=20)
for pedido in pagina["pedidos"]:
    print(pedido["numeroPedido"])
```

O [guia de Pedidos](docs/orders.md) cobre as 15 rotas, os filtros, as alterações de status e a confirmação da fila.

## Autenticação e limites

A primeira chamada autentica o cliente. A Uappi documenta 30 minutos de validade e revoga o token anterior a cada emissão. Em caso de 401 numa operação protegida, as tarefas compartilham a renovação e cada operação pode ser repetida uma vez. Um 401 na autenticação encerra a chamada.

| Operação | Chamadas por minuto | Intervalo mínimo |
| --- | ---: | ---: |
| Autenticar | 30 | 2 s |
| Listar marcas | 120 | 0,5 s |
| Consultar por ID ou código | 60 | 1 s |

Os intervalos são aplicados em memória entre inícios de chamadas, inclusive repetições. Processos, instâncias e servidores distintos têm contadores independentes. Evite sobrepor processos que usam as mesmas chaves, inclusive durante uma implantação.

Em caso de 429, o cliente pausa a operação afetada pelo prazo de `Retry-After` ou por 60 segundos se o valor estiver ausente ou inválido. Há uma única repetição por 429 para a chamada inteira, incluindo a autenticação. O prazo total padrão de 90 segundos inclui filas, rede e repetições. Se a espera ultrapassar o tempo restante, a chamada falha e a pausa continua valendo para as demais tarefas.

### Erros

Importe as exceções diretamente de `pyuappi`. Falhas da API derivam de `UappiError` e expõem `operation`, `status` e `request_id` quando disponíveis. Evite registrar URLs completas, cabeçalhos e corpos de requisição.

| Exceção | Significado |
| --- | --- |
| `ValueError` | Configuração ou parâmetro inválido |
| `AuthenticationError` | Autenticação recusada ou novo 401 após a renovação |
| `PermissionDeniedError` | A integração não tem acesso à rota (403) |
| `BrandNotFoundError` | Consulta individual de marca retornou 404 |
| `CategoryNotFoundError` | Consulta individual de categoria retornou 404 |
| `ProductNotFoundError` | Consulta individual de produto retornou 404 |
| `WarehouseNotFoundError` | Consulta individual de armazém retornou 404 |
| `RateLimitError` | Limite atingido ou espera inviável. `retry_after` indica os segundos restantes |
| `RequestTimeoutError` | Prazo esgotado |
| `TransportError` | Falha de comunicação |
| `InvalidResponseError` | Resposta de sucesso fora do formato esperado |
| `APIError` | Demais erros HTTP e redirecionamentos |

## Estrutura do projeto

O [cliente](src/pyuappi/client.py) conecta os serviços aos adaptadores. A aplicação e os modelos podem ser usados sem conhecer o transporte HTTP.

| Local em `src/pyuappi/` | Responsabilidade |
| --- | --- |
| [brands/](src/pyuappi/brands) | Modelos de marca, serviço `Brands` e interface `BrandReader`. |
| [categories/](src/pyuappi/categories) | Modelos, serviço `Categories` e interface `CategoryGateway`. |
| [media/](src/pyuappi/media) | Cadastro, atualização e exclusão de mídias de produtos. |
| [orders/](src/pyuappi/orders) | Serviço `Orders`, interface `OrderGateway` e modelos de pedidos. |
| [products/](src/pyuappi/products) | Serviço `Products`, interface `ProductGateway` e modelos separados em catálogo, lotes, reservas e alertas. |
| [warehouses/](src/pyuappi/warehouses) | Modelos, serviço `Warehouses` e interface `WarehouseGateway` para consulta e cadastro. |
| [pagination.py](src/pyuappi/pagination.py) | Informações de página e validação de limites compartilhadas. |
| [infrastructure/](src/pyuappi/infrastructure) | Adaptadores de cada recurso, sessão HTTP, autenticação e controle das cotas. |
| [infrastructure/routes.py](src/pyuappi/infrastructure/routes.py) | Métodos, caminhos, requisições por minuto e respostas esperadas. |
| [errors.py](src/pyuappi/errors.py) | Exceções públicas. |

Para incluir um recurso, defina os contratos em `models.py` e os casos de uso em `service.py`. Registre as rotas e implemente o adaptador em `infrastructure/`. Conecte o serviço em `UappiClient` com a sessão existente, exporte os tipos públicos e teste o contrato com respostas simuladas.

## Desenvolvimento

```sh
uv sync --locked
uv run python -m unittest discover
uvx ruff check src tests
uvx ruff format --check src tests
uvx mypy --strict --python-executable .venv/bin/python src tests/test_types.py
uv build
```

Os testes usam HTTPX MockTransport e credenciais fictícias. Antes da adoção, valide uma página, um código conhecido e uma marca inexistente em homologação. Consulte o [desenho técnico](docs/designs/pyuappi.md).
