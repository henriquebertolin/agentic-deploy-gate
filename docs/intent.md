# intent.md — Shop API

> Artefato do estágio **Plan**. Neste estudo ele é estático: representa a saída do
> estágio de planejamento consumida pelo estágio de Deploy.

## Problema
Pequenos lojistas precisam de uma API simples para cadastrar clientes, listar produtos
e registrar pedidos, sem perder dinheiro com pedidos inválidos ou vazamento de dados.

## Resultado esperado
- Clientes criam conta, fazem login e registram pedidos.
- Nenhum cliente vê pedidos de outro cliente.
- Preço final nunca fica abaixo do limite de desconto acordado com o financeiro.

## Usuários
- Cliente final (via app/web).
- Operador da loja (consulta pedidos).

## Restrições
- Dados pessoais (e-mail, senha) tratados conforme a LGPD: senhas nunca em texto claro,
  nem em logs.
- Segredos somente por variável de ambiente.
- Produção só recebe mudanças aprovadas por um humano responsável.

## Questões em aberto
- Integração com meio de pagamento (fora do escopo desta versão).
