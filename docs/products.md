# Produtos

Use a mesma instância de `UappiClient` para marcas e produtos. Os dicionários mantêm os campos originais. Os tipos de entrada e resposta estão em [products/models/](../src/pyuappi/products/models).

```python
from pyuappi import Product, ProductPage, UappiClient


async def consultar(client: UappiClient) -> Product:
    pagina: ProductPage = await client.products.list(sku=["0012", "A-01"], limit=20)
    print(pagina["info"]["total"])
    produto = await client.products.get_by_sku("0012")
    atributos = await client.products.attributes(produto["id"])
    print(atributos["atributos"])
    return produto
```

Nos métodos com `identifier`, um inteiro positivo seleciona o ID e uma string seleciona o SKU. Assim, `"0012"` preserva os zeros à esquerda. As páginas aceitam `offset=0` e `limit=100` por padrão. As duas filas aceitam apenas `limit` para paginação, de 1 a 100.

## Operações de client.products

Cada rota tem um contador próprio. Operações agrupadas na tabela têm a mesma cota individual. Os caminhos HTTP e os códigos de sucesso estão no [mapa de rotas](../src/pyuappi/infrastructure/routes.py).

| Método | Retorno | Chamadas por minuto |
| --- | --- | ---: |
| `list(offset, limit, sku=...)` | `ProductPage` | 120 |
| `get_by_id(product_id)` e `get_by_sku(sku)` compartilham a mesma rota | `Product` | 60 |
| `attributes(identifier, offset, limit)` | `AttributePage` | 10.000 |
| `create(data)`, `create_list(data)`, `create_bundle(data)` | `Product` | 60 |
| `update(identifier, data)`, `update_list(product_id, data)`, `update_bundle(product_id, data)` | `Product` | 60 |
| `update_hierarchy(identifier, attributes)` | `ProductHierarchy` | 60 |
| `update_stock(items)`, `update_prices(items)`, `assign_channels(items)` | `BatchResult` | 60 |
| `add_indications(items)`, `remove_indications(items)` | `BatchResult` | 60 |
| `create_pair_offers(items)`, `update_pair_offers(items)`, `remove_pair_offers(items)` | `BatchResult` | 60 |
| `reserves(offset, limit, status=..., origem=...)` | `ReservePage` | 120 |
| `get_reserve(reserve_id)` | `Reserve` | 60 |
| `queue(limit, data_atualizacao=..., servico=..., id_armazem=..., id_atributo=...)` | `ProductQueue` | 120 |
| `ack(identifier)` | `None` | 12.000 |
| `ack_many(identifiers)` | `None` | 1.000 |
| `stock_alerts(offset, limit)` | `StockAlertPage` | 240 |
| `stock_alert_queue(limit)` | `StockAlertQueue` | 60 locais |
| `ack_stock_alert(alert_id)` | `None` | 12.000 |

A [referência da Uappi](https://developers.uappi.com.br/docs/uappi/api/v2#products) omite a cota de leitura da fila de alertas. O cliente usa 60 chamadas por minuto como precaução e respeita 429. Para reservas, a tabela informa `reservas` e o exemplo usa `pedidos`. Leia com `pagina.get("reservas", pagina.get("pedidos", []))`.

## Gravações e filas

`ProductInput` permite atualizações parciais. Para criação, preencha os campos obrigatórios do tipo de produto segundo a Uappi. A plataforma valida as combinações de preços, atributos e componentes. A atualização de hierarquia pode criar novos produtos.

Os métodos em lote recebem os itens diretamente. O cliente monta o envelope JSON. Por exemplo, `await client.products.update_stock([{"sku": "0012", "estoque": 15}])` envia uma alteração de estoque. O campo `id` retornado identifica o lote aceito para processamento. Verifique a conclusão na Uappi antes de assumir que os itens foram alterados. Falhas de rede e respostas 5xx não geram novas tentativas automáticas, pois a gravação pode ter ocorrido.

A leitura da fila não confirma itens automaticamente. Após processar os itens com sucesso, use `ack` ou `ack_many` com os identificadores processados de `identificadoresFila`. Não misture IDs e SKUs na mesma confirmação. Para alertas, use `ack_stock_alert` com cada ID processado.
