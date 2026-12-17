# Pedidos

Use `client.orders` dentro do [contexto do cliente](../README.md#primeiro-uso). Os métodos são assíncronos e preservam as chaves da [API Uappi v2](https://developers.uappi.com.br/docs/uappi/api/v2#pedidos). Caminhos relativos a `/v2/orders`.

| Método Python | HTTP | Caminho | Sucesso | Req/min |
| --- | --- | --- | --- | ---: |
| list | GET | raiz | 200 | 120 |
| get | GET | /{numeroPedido} | 200 | 60 |
| transactions | GET | /{numeroPedido}/payments/transactions | 200 | 60 |
| create | POST | raiz | 201 | 60 |
| queue | GET | /queue | 200 | 120 |
| ack | DELETE | /queue/{numeroPedido} | 204 | 12000 |
| ack_many | DELETE | /queue | 204 | 1000 |
| update_status | PUT | /{numeroPedido}/status | 204 | 60 |
| create_internal_sale | POST | /internal-sale | 204 | 60 |
| update_more_info | PUT | /{numeroPedido}/more-info | 204 | 60 |
| blocking | GET | /blocking | 200 | 120 |
| update_blocking_status | PUT | /blocking/status | 200 | 120 |
| get_composition_change | GET | /change-composition/{idComposicao} | 200 | 60 |
| update_composition | PUT | /change-composition-batch | 200 | 60 |
| remove_composition | DELETE | /change-composition-batch | 204 | 60 |

## Consultas e subpedidos

```python
pagina = await client.orders.list(
    offset=0, limit=20, status=[1, 3], origem=["api", "connect"],
    dataEmissao=["2025-01-01", "2025-01-31"], assinatura=False,
)
for pedido in pagina["pedidos"]:
    numero = pedido["numeroPedido"]
    base = pedido.get("detalhes", {}).get("numeroPedidoBase")
    print(numero, base)
```

Para consultar um pedido, use `await client.orders.get("001-2")`. Para obter as transações, use `await client.orders.transactions("001-2")` e leia `transacoes`. A loja pode separar o pedido por armazém ou vendedor. Os subpedidos compartilham dados de pagamento. Somar esses pagamentos pode duplicar valores.

`list` e `blocking` usam `offset=0` e `limit=100` por padrão. A fila aceita apenas `limit` para paginação. O limite é de 1 a 100. Use os nomes originais dos filtros como argumentos. O cliente separa múltiplos valores com `|`.

- Lista e fila aceitam `status`, `tipo`, `idMarketplaceSeller`, `idArmazem`, `codigoArmazem`, `personalizacao`, `codigoUsuario`, `emailUsuario`, `idUsuario`, `idAssinatura` e `assinatura`. Use até dois armazéns e `idMarketplaceSeller=0` para pedidos da própria loja.
- A lista também aceita `origem` (até duas entre `api`, `connect` e `wapstore`), `dataEmissao`, `dataHistorico`, `order`, `idStatusRetroativo`, `idStatusDesconsiderado`, `tipoPreco`, `preVenda`, `idCliente`, `codigoCliente`, `documentoCliente` e `emailCliente`.
- A fila também aceita `possuiServico`. Use booleanos para esse filtro e para `assinatura`.
- Para bloqueios, use `blocking(status="pendente", usuario="01", identificador="codigo")`. Também é possível filtrar por `numeroPedido`. Os status de consulta são `pendente` e `aprovado`.

## Confirmação da fila

A leitura preserva a fila. A API pode omitir da lista de pedidos os registros indicados em `pedidosComErro`. Confirme somente os números que constam em `identificadoresFila` e foram persistidos com sucesso. No exemplo, a aplicação fornece a função assíncrona `processar_e_salvar`, que deve lançar uma exceção em caso de falha.

```python
fila = await client.orders.queue(limit=20)
salvos = set()
for pedido in fila["pedidos"]:
    await processar_e_salvar(pedido)
    salvos.add(pedido["numeroPedido"])

confirmados = [n for n in fila["identificadoresFila"] if n in salvos]
if confirmados:
    await client.orders.ack_many(confirmados)
```

Para confirmar um registro, use `await client.orders.ack(numero)`. A confirmação remove a atualização da fila e mantém o pedido. O processamento deve tolerar reentregas após falhas.

## Gravações

Os [modelos de entrada](../src/pyuappi/orders/models.py) descrevem os corpos das chamadas. O cliente verifica a estrutura e alguns limites. A loja valida as regras comerciais e os dados cadastrais.

- `create(dados)` recebe `OrderInput` e retorna `Order`. O campo `pagamento` é um objeto na entrada e uma lista na resposta. Use `numeroPedido` como referência, pois o exemplo de criação omite `idPedido`.
- `create_internal_sale(dados)` recebe `InternalSaleInput`. Defina `vendaInterna.enviarEmail` explicitamente.
- `update_status(numero, {"status": 7, "email": False, "sms": False})` exige as duas opções de notificação. Confira o ID de status da loja. Em pedidos divididos, altere cada subpedido. A API rejeita alterações no pedido base. Consulte os dados do pedido para identificar o vínculo.
- `update_more_info(numero, [{"hash": "origem", "valor": "site"}])` envia as informações adicionais.
- `update_blocking_status(email, atualizacoes)` recebe o e-mail do responsável e uma lista de `BlockingUpdate`. Para `pendente`, informe uma mudança em `situacaoBloqueio` para `analise` ou `aguardando`. A loja verifica a situação anterior.
- `update_composition([{"idPedidoItem": 3, "alteracao": {"quantidade": 1, "valorFrete": 0}}])` retorna o `id` do lote. Informe quantidade positiva ou frete não negativo. `remove_composition([3, 4])` remove itens pelos IDs dos itens do pedido. Para consultar o histórico, passe o ID da composição a `get_composition_change`.

As operações com sucesso 204 retornam `None`, inclusive venda interna e remoção de composição. A documentação também descreve respostas para essas duas operações. A atualização de bloqueios retorna `None` após o HTTP 200, pois não há esquema de resposta publicado. Confirme esses três comportamentos em homologação antes de depender dos retornos.

Em caso de timeout numa gravação, consulte o estado na loja antes de reenviar. Evite registrar URLs, transações e dados pessoais de pedidos. Consulte os [erros e limites](../README.md#autenticação-e-limites) do cliente.
