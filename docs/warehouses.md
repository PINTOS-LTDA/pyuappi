# Armazéns

Use `client.warehouses` com o [cliente autenticado](../README.md#primeiro-uso). As três operações seguem a [API de Armazéns da Uappi v2](https://developers.uappi.com.br/docs/uappi/api/v2#warehouses).

## Listar e consultar

```python
pagina = await client.warehouses.list(offset=0, limit=20, codigo="0001|CD-02")
for item in pagina["armazens"]:
    print(item["id"], item["nomeFantasia"])

if pagina["armazens"]:
    armazem = await client.warehouses.get_by_id(pagina["armazens"][0]["id"])
    print(armazem["codigo"], armazem["principal"])
```

Omita `codigo` para consultar todos os armazéns. Use uma string para preservar zeros à esquerda e separe vários códigos com `|`. A listagem retorna `WarehousePage` com `armazens` e `info`. O cliente envia `offset=0` e `limit=100` por padrão. O deslocamento deve ser não negativo e o limite deve ficar entre 1 e 100.

A consulta individual recebe um ID inteiro positivo e retorna `Warehouse`. A Uappi permite 240 listagens, 60 consultas individuais e 60 cadastros por minuto, com cotas independentes.

## Cadastrar

**Atenção.** Enviar `principal=True` redefine o armazém principal da loja. O cliente só envia esse campo quando você o informa.

Substitua os dados fictícios antes de executar. Informe o CNPJ alfanumérico com 14 caracteres e o CEP com 8 dígitos, ambos sem máscara.

```python
from pyuappi import WarehouseInput

dados: WarehouseInput = {
    "codigo": "0002",
    "razaoSocial": "Loja Exemplo Ltda",
    "nomeFantasia": "Depósito Centro",
    "cnpj": "12345678000195",
    "cep": "01001000",
    "endereco": "Praça da Sé",
    "numero": "10",
    "bairro": "Sé",
    "email": "deposito@example.org",
    "principal": False,
}
criado = await client.warehouses.create(dados)
print(criado["id"])
```

O cadastro retorna `Warehouse` após HTTP 201. Envie `numeroTabela` como inteiro e `cnaesBloqueados` como lista de inteiros. Na resposta, a tabela é textual e os CNAEs podem vir como strings ou números. O cliente preserva os valores recebidos.

## Erros

Entradas inválidas geram `ValueError` antes da autenticação. Um 404 em `get_by_id` gera `WarehouseNotFoundError`. Nas outras operações, gera `APIError`. Um status de sucesso inesperado ou uma estrutura de resposta inválida gera `InvalidResponseError`. Se o cadastro exceder o tempo limite (`RequestTimeoutError`), consulte o código antes de tentar novamente.
