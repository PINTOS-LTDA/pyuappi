# Mídias

Use `client.media` dentro do [contexto do cliente](../README.md#primeiro-uso). Os caminhos da [API Uappi v2](https://developers.uappi.com.br/docs/uappi/api/v2#midias) são relativos a `/v2/media/products`.

| Método | HTTP | Caminho | Itens por chamada | Sucesso | Chamadas/min |
| --- | --- | --- | --- | --- | ---: |
| `create` | POST | /{idSkuProduto} | 1 a 10 imagens | 200 | 10 |
| `update` | PUT | /{idSkuProduto} | 1 a 5 mídias | 200 | 120 |
| `delete` | DELETE | raiz | Um ou mais IDs de mídia | 204 | 120 |

Para cadastrar ou atualizar, identifique o produto pelo ID inteiro positivo ou pelo SKU textual. Por exemplo, `"0012"` preserva os zeros à esquerda e seleciona o SKU. As duas formas compartilham a cota de cada operação.

## Cadastrar imagens

Informe `tipo="imagem"` e uma única fonte por item. Use `url` para uma imagem HTTP(S) acessível à Uappi ou `arquivoCodificado` para o conteúdo em Base64 sem o prefixo de uma URL de dados. É possível combinar as duas formas no mesmo lote.

```python
from pyuappi import MediaInput

midias = client.media
imagens: list[MediaInput] = [
    {
        "tipo": "imagem",
        "url": "https://loja.exemplo.com.br/frente.jpg",
        "label": "Frente",
        "ordem": 1,
        "idAtributoSimples": 0,
    },
]
criadas = await midias.create("0012", imagens)
id_midia = criadas[0]["id"]
```

Para enviar uma imagem já codificada, passe o texto Base64 no lugar da URL.

```python
from pyuappi import Base64Image


async def cadastrar_verso(conteudo_base64: str) -> int:
    verso: Base64Image = {
        "tipo": "imagem",
        "arquivoCodificado": conteudo_base64,
        "label": "Verso",
        "ordem": 2,
    }
    resultado = await midias.create("0012", [verso])
    return resultado[0]["id"]
```

## Atualizar

Informe o ID da mídia em cada item. Os campos editáveis são `ordem`, `label` e `idAtributoSimples`. Para enviar outro arquivo, use `create`.

```python
atualizadas = await midias.update("0012", [
    {"id": id_midia, "label": "Vista frontal", "ordem": 2},
])
for imagem in atualizadas:
    print(imagem["id"], imagem["ordem"], imagem["url"])
```

O cadastro e a atualização retornam uma lista de [MediaResult](../src/pyuappi/media/models.py). A Uappi pode ajustar a ordem conforme as imagens já vinculadas ao produto. Use a posição retornada pela API.

## Excluir

A exclusão recebe apenas os IDs das mídias. Confira os IDs antes de executar o exemplo, pois ele remove a imagem cadastrada acima.

```python
await midias.delete([id_midia])
```

Em caso de sucesso, `delete` retorna `None`. A Uappi não informa um limite de IDs por chamada. Se houver falha de comunicação durante uma gravação, confira as mídias do produto antes de tentar novamente.
