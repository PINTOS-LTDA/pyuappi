# Categorias

Use `client.categories` dentro do [contexto do cliente](../README.md#primeiro-uso). Os caminhos da [API Uappi v2](https://developers.uappi.com.br/docs/uappi/api/v2#categories) são relativos a `/v2/categories`.

| Método | HTTP | Caminho | Sucesso | Chamadas/min |
| --- | --- | --- | --- | ---: |
| `list` | GET | raiz | 200 | 120 |
| `get_by_id`, `get_by_code` | GET | /{idCategoria} | 200 | 60 |
| `create` | POST | raiz | 201 | 120 |
| `update` | PUT | /{idCategoria} | 200 | 120 |
| `create_batch` | POST | /batch | 200 | 120 |
| `update_batch` | PUT | /batch | 200 | 120 |

## Consultar

A paginação começa em zero e aceita de 1 a 100 itens. A consulta individual usa um ID inteiro positivo ou um código textual. As duas formas compartilham a mesma cota e lançam `CategoryNotFoundError` em caso de 404.

```python
categorias = client.categories
pagina = await categorias.list(offset=0, limit=100)
for item in pagina["categorias"]:
    print(item["nome"], item.get("canaisVenda", []))

por_id = await categorias.get_by_id(7)
por_codigo = await categorias.get_by_code("001")
```

## Criar e atualizar

A criação exige `nome`, `titulo`, `descricao`, `descricaoLonga` e `ativo`. Para criar uma subcategoria, informe `idCategoriaPai` ou `codigoCategoriaPai`. Use uma lista de inteiros em `canaisVenda`. O cliente preserva o canal zero.

```python
from pyuappi import CategoryInput

dados: CategoryInput = {
    "codigo": "001",
    "nome": "Calçados",
    "titulo": "Calçados",
    "descricao": "Sapatos e tênis",
    "descricaoLonga": "Calçados para o dia a dia",
    "ativo": False,
    "canaisVenda": [0, 54],
}
criada = await categorias.create(dados)
await categorias.update("001", {"ativo": True})
await categorias.update(criada["id"], {"codigo": ""})
```

A atualização envia somente os campos fornecidos. O último exemplo envia um código vazio pelo ID da categoria. Um código vazio é inválido como chave de busca.

## Gravar em lote

Cada lote precisa de pelo menos um item. Na atualização, informe `identificador` em cada item com o campo correspondente. Para trocar o código, localize a categoria por ID.

```python
resultado = await categorias.create_batch([
    {**dados, "codigo": "002", "nome": "Sapatos"},
    {**dados, "codigo": "003", "nome": "Tênis"},
])
sapatos = next(c for c in resultado["categorias"] if c["codigo"] == "002")
atualizadas = await categorias.update_batch([
    {"identificador": "id", "id": sapatos["id"], "codigo": "004"},
    {"identificador": "codigo", "codigo": "003", "ativo": True},
])
```

Os lotes usam a chave `categorias` na requisição e na resposta, sem paginação. Os exemplos da Uappi mostram `marcas`, enquanto as tabelas indicam `categorias`. As tabelas também descrevem `canaisVenda` como objeto e os exemplos mostram listas. Valide esses formatos em homologação. Se a resposta for inválida, consulte os registros antes de repetir uma gravação, pois a loja pode já ter aplicado a mudança.
