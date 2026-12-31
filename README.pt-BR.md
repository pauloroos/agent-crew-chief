<div align="center">

<img src="assets/logo.svg" alt="logo do agent-crew-chief" width="128" height="128">

# agent-crew-chief

**Um chefe, pilotos independentes e uma nota para cada tarefa.**

Passe ao agente um pedido ou um card pronto do Plane. Ele despacha pilotos diretamente em worktrees isolados com [Orca](https://github.com/stablyai/orca) ou Git, verifica cada tarefa e entrega um pull request.

[![CI](https://github.com/pauloroos/agent-crew-chief/actions/workflows/ci.yml/badge.svg)](https://github.com/pauloroos/agent-crew-chief/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/pauloroos/agent-crew-chief?color=f59e0b)](https://github.com/pauloroos/agent-crew-chief/releases/latest)
[![Python](https://img.shields.io/badge/python-3.11%2B-0f766e)](#instalar)
[![Dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-0f766e)](#instalar)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-1e1b4b)](LICENSE)

[English](README.md) · **Português**

</div>

---

## O que é o ACC

Duas coisas, as duas instaladas no seu projeto:

- **Uma skill** (`crew-chief`) para o agente de código que você já usa: Claude
  Code, Codex, OpenCode, Gemini CLI ou Cursor. O agente com quem você fala vira
  o chefe de equipe; outros agentes, cada um no seu worktree, são os pilotos.
- **Um placar de modelos**, um CLI pequeno em Python sem dependências. Cada job
  recebe uma nota de 0 a 100, e a próxima escolha usa essas notas.

Primeira vez? Faça o [tutorial](docs/tutorial.pt-BR.md) num projeto de exemplo
minúsculo que vem com o ACC.

## O método Pit Wall

O chefe despacha os pilotos diretamente. O engenheiro de corrida é opcional com
`ACC launch --engineer`. Cada card gera uma branch de integração e um pull request.

1. Um card pronto no Plane com escopo e critérios de aceite já aprova aquele escopo.
   O `ACC spec-import` preserva a spec aprovada e registra o SHA-256 em
   `approved.json`. Nos demais pedidos grandes, há uma spec e uma parada para
   aprovação. O chefe procura os fatos sozinho e só pergunta o que muda o resultado, em
   até 3 rodadas de até 5 perguntas, cada uma com a resposta que ele recomenda ("sim"
   aceita). O que ele supôs fica no `spec.md`, em Assumptions, e aparece na parada.
   Rodadas sem supervisão registram as premissas e seguem.
2. Planeje até quatro trilhas independentes. Execute em série mudanças nos mesmos
   arquivos, contratos em alteração, migrações compartilhadas e dependências, até entre cards.
3. Escolha com `ACC pick --kind code --json --max-cost included`. O ritmo (pace)
   define o teto padrão (eco free, race e push included). Pilotos gratuitos exigem
   autorização, baixo risco e teste objetivo. Trabalho pago exige autorização.
   Exclua modelos inadequados. Vale o menor teto entre a opção e `CREW_CHIEF_MAX_COST`.
   Só a ausência dos arquivos de modelos permite usar apenas o histórico. Lista
   vazia ou ausência de candidato retorna código 1 e erro JSON com pick nulo. Não despache.
4. Cada **Stint** usa um worktree da trilha e `templates/driver.md`. Antes de
   despachar, o chefe confere os fatos do pedido e escreve nele o que está supondo. Depois
   lê o diff, repete o teste e registra uma nota por tarefa com `ACC record`. A correção é a
   mesma tarefa: entra em `--returns` e `--cause`. Cabe um pit stop por
   tentativa sobre o trabalho existente e um **Relay** por tarefa no mesmo teto.
   Repita `--exclude agente:modelo` para cada modelo que falhou. Fresh tyres exige
   despacho encerrado, base conferida e worktree exclusivo antes de reset ou
   limpeza. Na dúvida, preserve o trabalho.
5. A vistoria (**Scrutineering**) só vale para risco alto (autenticação, dinheiro,
   dados, concorrência). Use piloto forte e um fiscal forte de outra família em
   modo de leitura. Se faltar fiscal, mantenha a revisão pendente. Confira os
   achados e registre a nota como `review`.
6. Integre as trilhas, rode a suíte e `ACC smoke`, faça push da branch de trabalho
   conforme as regras do repositório e abra o PR para o dono.

### Autorize o chefe

Antes de usar `ACC launch --crew` (padrão), coloque os IDs fortes aprovados em ordem
de preferência em `~/.crew-chief/chief.toml` (ou `$CREW_CHIEF_HOME/chief.toml`).
Substitua os valores do exemplo.

```toml
combo = "crew-chief"
models = ["provider/strong-a", "provider/strong-b"]
probe = ["/opt/team/check-route"]
```

Forneça um executável local confiável. O ACC acrescenta o combo e o agente aos
argumentos. Ele deve devolver um array JSON de rotas concretas disponíveis e
autorizadas, como `[{"model":"provider/strong-a","cost":"included","fallback":false}]`.
O provedor deve garantir a rota fixa sem substituição. O ACC só aceita rotas
included, cheap ou paid da lista. A opção `--model` restringe a escolha.
No início e a cada retomada, o ACC verifica a rota e passa o ID concreto.
Se a verificação falhar, inclusive por falta de configuração, o launcher mantém
o pedido e a sessão, registra um aviso por indisponibilidade e grava o horário
Unix da próxima tentativa em `<id>.retry.json`. Enquanto estiver ativo, tenta de
novo em 60 segundos e dobra o intervalo até 15 minutos. Isso vale
só para `ACC launch --crew`: quando você mesmo abre o chefe, num terminal ou num
chat, o modelo foi escolha sua e nada é conferido.

## Dois modos

O chefe de equipe escolhe no começo de cada execução:

| | Modo Orca | Modo segundo plano |
| --- | --- | --- |
| Quando | `orca status --json` mostra um Orca rodando | nos outros casos, ou quando você pede |
| Onde você roda o chefe de equipe | num terminal do Orca no projeto | qualquer terminal, VS Code, qualquer CLI |
| Trilhas | worktrees do Orca (`orca worktree create`), mostradas dentro da do chefe de equipe quando ele roda numa worktree do projeto | `git worktree add ../<repo>-acc-<trilha>` |
| Pilotos | `orca orchestration worker-start --spec-file <pedido>` ou `orca terminal create` | `claude -p`, `codex exec` ou `opencode run` em segundo plano |
| Acompanhamento | painel do Orca, `check --wait`, perguntas dos pilotos | processo vivo, commits novos, arquivos alterados, `../<repo>-acc-logs/*.log` |

No modo Orca, uma trilha também pode rodar em outra máquina cujo Orca esteja pareado
com este (`orca environment list`): a worktree é criada lá com `--environment
<servidor>`, e o piloto é aberto com `worker-start --on <servidor>`.

Pilotos em segundo plano precisam de instruções completas. Investigue a inatividade
pelo estado do processo, commits e logs antes de considerar o encerramento.

## Acompanhar uma rodada

No Orca, cada trilha é uma worktree `<slug>-<trilha>` com o piloto dentro. Sem o
Orca, procure `acc-<slug>-<trilha>-<tarefa>-<papel>[-<n>]` na pasta
`../<repo>-acc-logs/` (pedido, log, PID e achados da revisão). O piloto informa
SHA, comando de teste, resultado e pendência em um worker_done ou no fim do log.
O chefe relata risco, ritmo, tentativas, notas e PR e depois faz a limpeza.

## O kit de skills

O instalador também copia cinco skills ao lado da `crew-chief`, e toda spec de
job manda os pilotos usarem:

| Skill | De | Para quê |
| --- | --- | --- |
| `test-driven-development` | superpowers | mudanças de código: teste primeiro |
| `systematic-debugging` | superpowers | bugs: achar a causa antes de corrigir |
| `verification-before-completion` | superpowers | rodar a verificação antes de dizer "pronto" (o chefe de equipe também, antes do PR) |
| `ponytail` | ponytail | a menor mudança completa |
| `ponytail-review` | ponytail | uma revisão de qualidade de uma mudança |

Cada cópia leva um arquivo marcador `.installed-by-agent-crew-chief`. Uma pasta
com o mesmo nome mas sem marcador é sua e nunca é tocada. Pule um kit com
`--no-superpowers` ou `--no-ponytail` (cópias que já estão lá ficam como
estão). Um piloto sem as skills lê a regra como orientação simples.

## O placar

As notas ficam em `~/.crew-chief/ledger.jsonl` (ou `$CREW_CHIEF_HOME`), fora
de qualquer repositório: nada aparece nos seus pull requests, e um modelo
avaliado num projeto ajuda a escolha no próximo.

```text

## code

| model | score | n | pass | minutes | cost | last |
| --- | --- | --- | --- | --- | --- | --- |
| opencode:<modelo> | 81.4 | 6 | 83% | 9.5 | free | 2026-10-30 |
| codex:<modelo> (high) | 78.2 | 3 | 100% | 14.0 | included | 2026-10-31 |
```

- **score**: uma média ponderada das notas. Uma nota pesa metade depois de 30
  dias, um quarto depois de 60, para um modelo que mudou na origem se
  recuperar; uma nota imaginária de 50 entra sempre, então um único 100 de
  sorte aparece como 75.
- **n**: jobs avaliados. **pass**: fração de jobs com resultado `pass`.
  **minutes**: média de minutos por job. **last**: data da nota mais recente.
- **cost**: a faixa do último job: `free`, `included` (um plano que você já
  paga), `cheap`, `paid`. Um modelo sem custo registrado conta como o mais caro.

O `ACC record` recusa dois enganos certos: um `pass` com nota abaixo de 40 (a
escala é de 0 a 100, então 8 de 10 é 80) e, fora de um repositório git, uma nota
sem `--project`. Um modelo que não está no seu `models.toml` é registrado, com um
aviso. Quando o modelo está nessa lista, vale o custo escrito lá, mesmo com outro
`--cost`, e uma linha na saída de erro avisa. O `--project` também aceita um caminho ou
`dono/repo` e guarda a última parte. Os comandos que leem o ledger pulam a linha que não conseguem ler como
nota e dizem quantas foram na saída de erro; a linha continua no arquivo.

**Como o `pick` escolhe:** entre os modelos com score ≥ 70 em ≥ 2 jobs, ele
sorteia um da faixa mais barata, para não esgotar a cota de um só. Se nenhum
chegou lá ainda, aponta um modelo do seu `models.toml` sem nota naquele tipo de
trabalho, começando pela faixa mais barata. Só quando todos já foram testados ele
aponta o melhor score até agora (empate vai para o mais barato) e avisa "not proven
yet". `--max-cost` tira antes todo modelo acima daquela faixa.

### Devoluções e motivos

A nota diz como o trabalho ficou no fim. Duas opções do `ACC record` dizem o que foi preciso
para chegar lá:

- `--returns <n>`: quantas vezes o chefe devolveu o trabalho depois que o piloto disse que
  estava pronto. 0 quer dizer pronto de primeira. O que o próprio chefe consertou não conta.
- `--cause <a,b>`: o que estava errado, separado por vírgula. Também vale com `--returns 0`,
  quando o chefe acertou um detalhe ou o provedor caiu.

| Motivo | O que quer dizer |
| --- | --- |
| `brief` | o pedido estava incompleto ou errado |
| `missed` | faltou fazer parte do pedido |
| `screen` | a aparência da tela estava errada |
| `polish` | faltou acabamento: texto, espaço, detalhes pequenos |
| `real-data` | só falhou com dado real |
| `regression` | quebrou algo que funcionava |
| `bloat` | tinha código demais para o trabalho |
| `rule` | descumpriu uma regra do projeto |
| `after-merge` | o problema apareceu depois da mescla |
| `stopped` | o piloto parou no meio |
| `provider` | o provedor do modelo caiu ou recusou a chamada |
| `tooling` | a máquina ou uma ferramenta atrapalhou |
| `external` | esperou alguém de fora da equipe |

Outra palavra (letras sem acento, números e hífen, até 40) é aceita e aparece como foi escrita.
Notas sem esses campos continuam valendo para o `score` e o `pick`, que não leem os dois.

### O placar em página

`ACC board` escreve `~/.crew-chief/board.html` (ao lado do ledger) e mostra o caminho e um
resumo de uma linha:

```text
page: /home/voce/.crew-chief/board.html
77 delivered, 56% ready the first time (40 of 72), 0.5 returns per job, 31 by a free model
```

![A página do placar com dados de exemplo](assets/board.png)

A página tem filtros por projeto, tipo e custo, as entregas por dia, semana ou mês, por que os
trabalhos voltaram, um antes e depois para o dia que você escolher, e os modelos. Aparece em
português ou inglês, conforme o seu navegador, com um botão para trocar. Revisões e coordenação
ficam de fora da conta.

- **Depois de criada, ela se mantém em dia:** `ACC record`, `merge`, `import` e `sync` a
  reescrevem. Apague o arquivo para parar com isso.
- `ACC board --demo` escreve `board-demo.html` com dados de exemplo, para ver antes de ter notas.
- `ACC board --open` abre no navegador.
- `ACC board --serve [porta]` mostra em `http://127.0.0.1:8765/`, só neste computador, até o
  Ctrl+C. A porta 0 escolhe uma livre.

É um arquivo só, sem acesso à rede e sem nenhum modelo envolvido. Guarda nomes de projeto,
tipos, modelos, custos, datas e números, nunca o título ou a observação de um trabalho, e o
`ACC sync` não o envia.

## Placar em várias máquinas

O ledger (`~/.crew-chief/ledger.jsonl`) é por máquina. Dois jeitos opcionais
de juntar as notas; sem configuração, nada muda.

- **Juntar um arquivo.** Copie o `ledger.jsonl` de outra máquina e rode
  `ACC merge <arquivo>`. Notas novas são adicionadas, duplicadas são puladas
  e rodar de novo adiciona 0.
- **Sincronizar por um repositório git privado.** Em cada máquina, uma vez:
  `ACC sync --init git@github.com:<you>/crew-chief-ledger.git`. Depois,
  `ACC sync` puxa, deduplica e envia. Só o `ledger.jsonl` é compartilhado
  (o `models.toml` fica por máquina porque cada uma acessa modelos diferentes).
  O union merge do git (`.gitattributes`: `ledger.jsonl merge=union`) torna
  acréscimos concorrentes seguros. Usa o acesso git que você já tem; nenhum
  token é pedido, guardado ou criado. O repositório precisa ser privado.
- **Um repositório para tudo.** O `ACC sync` também leva
  `jobs/<máquina>/<AAAA-MM>.jsonl`: uma linha de resumo por rodada que o ACC
  lançou ou que deixou pasta de logs. O chefe de equipe grava essa linha com
  `ACC summary` na entrega, antes de essa pasta sumir: `id`, `maquina`, `repo`, `inicio`, `fim`, `minutos`, `rc`,
  `modelos_usados` (as notas desta máquina para o repo durante a rodada),
  `vereditos_fiscal` (o último `VERDICT:` de cada fiscal), `erros` (linhas
  dos `.log` que falam de cota, 429, timeout ou `outside_write`), `pr_url`,
  `card` (`$CREW_CHIEF_CARD`, o id do card do lançador), `spec_sha256` (a spec
  aprovada do `ACC spec-import` desta rodada, ou `--spec <pasta>`) e
  `spec_divergente` (true, e saída 1, quando o `spec.md` commitado no HEAD, o
  `approved.json`, a nota de importação na pasta de logs e o
  `$CREW_CHIEF_SPEC_SHA256` de um lançador não batem todos; essa variável
  definida sem spec importada conta como spec perdida).
  Qualquer outra rodada não tem horário nem modelo para resumir, então não grava. Só contam
  as notas gravadas antes dele, por isso o chefe de equipe dá as notas
  primeiro. Quando um lançador define `CREW_CHIEF_JOB_ID`, arquivos mais
  antigos que o início dele (pasta deixada por uma rodada anterior) são
  ignorados; `--project dono/repo` também casa com as notas de `repo`.
  Nunca um brief, uma linha de log ou um diff, e o filtro de segredos passa
  por ela. Um lançador (agendador, ponte, CI) também pode gravar linhas ali:
  com `CREW_CHIEF_JOB_ID` (o id dele; `AAAAMMDD-HHMMSS-xxxxxx` em UTC também
  dá o início) e `CREW_CHIEF_COORDINATOR` (`agente:modelo`) no ambiente do
  chefe de equipe, o `ACC summary` usa os dois, e uma segunda linha com o
  mesmo id nunca é gravada; assim o lançador pula os ids que já estão lá. Uma
  configuração antiga ganha as linhas de `jobs/` no `.gitignore` e no
  `.gitattributes` no próximo sync.

Toda nota leva `machine`: `$CREW_CHIEF_MACHINE` ou, sem ela, o nome do host
(defina a variável em containers, cujo nome de host muda). O texto livre da
nota passa antes por um filtro de segredos: tokens do GitHub, estilo OpenAI,
Slack e AWS, JWTs, chaves privadas, pares `password=...` e sequências longas
que misturam letras e números viram `[redacted]`. O sync nunca roda sozinho:
agende o `ACC sync` (cron, timer do systemd, Agendador de Tarefas) se quiser
que ele rode sem ninguém lembrar. Notas, resumos e sync usam uma trava de
arquivo (`~/.crew-chief/.lock`): a nota gravada no meio de um sync espera por
ele em vez de se perder; uma trava com mais de 5 minutos é tida como deixada
por um processo morto e é quebrada.

## Lançar uma rodada inteira

`ACC launch` começa uma rodada a partir de um arquivo de pedido e te deixa livre: o agente
trabalha num terminal do [Orca](https://github.com/stablyai/orca) que você acompanha no
computador ou no celular quando o Orca roda naquela máquina, e em segundo plano quando não.
Nos dois casos a pasta do job (`--job-dir`, senão `$CREW_CHIEF_JOB_DIR`, senão
`~/.crew-chief/runs`; `ACC runs` e `ACC compare` leem o mesmo padrão) ganha `<id>.prompt.md`,
`.run.sh`, `.meta.json`, `.pid`, `.log` e `.rc`.

```bash
ACC launch --brief pedido.md                    # --crew (padrão): o agente roda o método ACC
ACC launch --brief pedido.md --direct           # o mesmo pedido sem ACC, para comparar
ACC launch --brief pedido.md --agent claude --model opus --timeout 2h --where background
ACC launch --engineer --slug <slug> --lane <lane> --brief <arquivo>  # inicia o engenheiro da lane: aba do Orca quando o Orca roda, senão em segundo plano
ACC runs                                        # todas as rodadas e o estado delas
ACC runs <id>                                   # uma rodada e o fim do log
ACC compare --since 2026-11-01                  # crew x direct: terminadas, ok, com PR, minutos
```

O chefe lançado inicia pilotos com `ACC launch --direct` e acompanha com `ACC runs <id>`.
Só o engenheiro solicitado explicitamente usa `ACC pick --kind coordinate`.

Um chefe de equipe lançado que encerra o turno com rc 0 antes de o `ACC summary` gravar a
linha do job (disse "vou esperar" e parou) é retomado na própria sessão com uma mensagem para
esperar os pilotos, abrir o pull request e rodar o `ACC summary`: até 3 vezes (`opencode
run --session`, `claude --resume`). Se ainda assim nada, a rodada termina com rc 5 e o log diz
`coordenador encerrou sem entrega 3x`. O Codex não é retomado, só recebe rc 5.

`--agent` é `opencode` (padrão), `claude` ou `codex`. Um lançador (agendador, ponte de bots)
passa `--id` e `--job-dir` para os arquivos ficarem onde ele lê; `CREW_CHIEF_CARD`,
`CREW_CHIEF_SPEC_SHA256` e `CREW_CHIEF_MACHINE` no ambiente dele chegam à rodada, e a rodada
recebe `CREW_CHIEF_JOB_ID`, então o `ACC summary` grava a linha com o mesmo id que o
`ACC compare` lê para achar o pull request. No Windows a rodada precisa do Git Bash.

## Seus modelos

Diga ao ACC quais modelos você tem. Dois arquivos opcionais, lidos com o
`tomllib` do Python:

- **global:** `~/.crew-chief/models.toml` (ou `$CREW_CHIEF_HOME/models.toml`);
- **projeto:** `.crew-chief/models.toml` na raiz do repositório. Todo worktree
  lê o arquivo do checkout principal. Faça commit para compartilhar com o
  time, ou coloque no `.gitignore`.

```toml
[[model]]
agent  = "opencode"          # CLI / agente do Orca: opencode, claude, codex, gemini, cursor, ...
model  = "provider/model-a"  # o valor exato do --model
cost   = "free"              # free | included | cheap | paid
kinds  = ["code", "tests"]   # opcional; ausente = todos os tipos
note   = "dia a dia"         # opcional; mostrado ao chefe de equipe
```

A lista global e a do projeto se juntam. Uma entrada do projeto com o mesmo
`agent` e `model` muda só os campos que ela define (`enabled = false` desliga
aquele modelo aqui); `inherit = false` no arquivo do projeto ignora a lista
global. `ACC models` mostra a lista efetiva: de onde veio cada modelo, as
notas e as observações. Depois da tabela ele imprime
`graded but not listed: <agent:model> (<kind> <score>, n <n>)` para executores
que têm notas mas não estão no `models.toml`, para você poder adicioná-los.
Com uma lista, o `ACC pick` e o chefe de equipe escolhem só entre esses modelos;
um modelo sem nota ainda é testado, e a nota que você registrar decide. Sem
nenhum arquivo, nada muda. Um arquivo quebrado para o comando com
`<caminho>: <problema>`. Um exemplo para copiar está em
[`examples/models.toml`](examples/models.toml).

O arquivo guarda só nomes. Nunca coloque chaves ou tokens nele; o ACC não lê
nenhum campo secreto.

## Usando

Fale com o seu agente; comece com "ACC". Exemplos de pedido:

- Correção pequena (sem spec): *"ACC, corrige o erro de um a mais no
  `paginate()` em `src/api/list.py` e adiciona um teste."*
- Feature (spec, uma parada para aprovar): *"ACC, adiciona exportação CSV na
  página de relatórios: um botão, um endpoint e testes."*
- Como está indo: *"ACC, como estão os modelos?"* A resposta é a última linha do
  `ACC board` e o caminho da página.
- Pesquisa ou revisão: *"ACC, revisa o módulo de autenticação atrás de
  problemas de segurança e compara dois modelos nisso."* / *"ACC, pesquisa como
  poderíamos fazer cache dos resultados da busca; sem mudar código."*

Conduzindo uma execução:

- **Pular a spec:** diga "sem spec" (ou "run directly").
- **Forçar o modo segundo plano:** diga "sem Orca" (ou "modo segundo plano").
- **Limitar custo:** diga "só modelos grátis" ou "nada acima de included"; o
  chefe de equipe passa `--max-cost free|included|cheap|paid` para o `ACC pick`.

Os quinze comandos. `ACC` é `python3 -I .agents/skills/crew-chief/scripts/crew-chief.py`
(ou `.claude/skills/...`) num projeto com a skill instalada, e o mesmo caminho
dentro de `~/` quando ela está instalada na máquina toda. No Windows é
`python -I`:

```text
ACC models [--json]            # seus modelos declarados, com as notas deles
ACC pick --kind code [--max-cost free|included|cheap|paid] [--json]
ACC record --kind code --agent opencode --model <modelo> --cost free --outcome pass --score 85 --minutes 12 [--returns <n>] [--cause <a,b>] [--effort <e>] [--lane <trilha>] [--job "<título>"] [--note "<por quê>"] [--project <nome>]
ACC score [--kind code] [--project <nome>] [--json]
ACC board [--demo] [--open] [--serve [<porta>]]  # o placar em página, board.html ao lado do ledger
ACC import /caminho/do/projeto     # notas guardadas pelo ACC 0.6 em docs/crew-chief/jobs
ACC summary --job <slug> [--pr <url>] [--rc 1] [--logs <pasta>] [--spec <pasta>]  # uma linha sobre a rodada, antes de os logs sumirem
ACC merge <arquivo>                # junta um ledger copiado de outra máquina
ACC spec-import <arquivo> [--anexo <arquivo>]... --slug <slug>  # spec aprovada, byte a byte, em specs/<NNN>-<slug>/
ACC sync [--init <url>]            # sincroniza o ledger.jsonl por um repo git privado
ACC launch --brief <arquivo> [--crew|--direct] [--agent opencode|claude|codex] [--model <m>]  # lança uma rodada inteira
ACC runs [<id>]                    # rodadas lançadas, ou uma com o fim do log
ACC compare [--since AAAA-MM-DD]   # rodadas crew x direct
ACC wait-children <id> [--max 4h] # espera as frentes de uma rodada (o roteiro chama antes de retomar)
ACC smoke [--repo .] [--no-preview] # sobe o app, chama as rotas e fotografa as telas ao lado dos protótipos
```

Tipos: `code`, `tests`, `refactor`, `design`, `docs`, `research`,
`diagnosis`, `data`, `review`, `coordinate`.

## Instalar

Você precisa de Python 3.11+, git e pelo menos um CLI de agente (`claude`,
`codex` ou `opencode`). O [Orca](https://github.com/stablyai/orca) é opcional. No
Windows, digite `python` onde os comandos abaixo dizem `python3`.

```bash
git clone --branch v0.20.0 https://github.com/pauloroos/agent-crew-chief
python3 agent-crew-chief/install.py /caminho/do/projeto
```

Sem git? Baixe `agent-crew-chief-v0.20.0.zip` das
[releases](https://github.com/pauloroos/agent-crew-chief/releases/tag/v0.20.0),
descompacte e rode `python3 install.py /caminho/do/projeto` na pasta descompactada.

O `install.py` copia a skill e o kit para `.claude/skills/`, `.agents/skills/`
e `.gemini/skills/`, e põe um trecho curto entre
`<!-- BEGIN:agent-crew-chief -->` e `<!-- END:agent-crew-chief -->` no
`AGENTS.md` e no `CLAUDE.md`, no `GEMINI.md` (só se existir) e em
`.cursor/rules/agent-crew-chief.mdc` (só se `.cursor/` existir). Um
`CLAUDE.md` que só contém `@AGENTS.md` fica como está; `--force-snippet`
recoloca um trecho cujos marcadores você removeu. Faça commit dos arquivos
instalados, para todo worktree de trilha ter as skills também.

O chefe lê sempre o `SKILL.md`. Os outros arquivos da skill são abertos quando servem:
`pit-wall.md` (o método em detalhe), `spec-first.md` (pedido que precisa de spec ou traz
uma aprovada), `without-orca.md` (modo segundo plano) e `launcher.md` (`ACC launch`).

Para todos os repositórios da máquina de uma vez (em `~/.claude`, `~/.agents`,
`~/.gemini`; as mesmas flags `--no-superpowers` / `--no-ponytail`, mais `--dry-run`):

```bash
python3 -I agent-crew-chief/skill/crew-chief/scripts/install_machine_wide.py
```

Depois é só dizer ao seu agente "ACC, faz X".

## Atualizar

```bash
git -C agent-crew-chief fetch --tags
git -C agent-crew-chief checkout v0.20.0
python3 agent-crew-chief/install.py /caminho/do/projeto
```

O instalador troca as próprias cópias e o próprio trecho; arquivos que só
diferem no fim de linha ficam como estão. O ledger em `~/.crew-chief/` nunca é
tocado.

## Vindo da 0.6 ou da 0.7

- **Da 0.7:** rode o instalador de novo. Você ganha a etapa de spec, o kit e o
  modo segundo plano; o placar é o mesmo arquivo.
- **Da 0.6:** o maestro, o motor de despacho, os slots e as preferências por
  projeto não voltam. As cópias do kit que a 0.6 instalou têm o mesmo marcador
  e são atualizadas no lugar. Traga as notas antigas para o placar uma vez com
  `ACC import <projeto>`; depois a pasta `docs/crew-chief/` antiga pode ser apagada.

## Créditos

O kit vem incluído no repositório sob as próprias licenças MIT (versões no
arquivo `VERSION` de cada um):

- [superpowers](https://github.com/obra/superpowers) v7.0.1, de Jesse Vincent:
  veja [vendor/superpowers/LICENSE](vendor/superpowers/LICENSE).
- [ponytail](https://github.com/DietrichGebert/ponytail) v5.3.2, de
  DietrichGebert: veja [vendor/ponytail/LICENSE](vendor/ponytail/LICENSE).

A entrevista em rodadas, com uma resposta recomendada em cada pergunta, segue a ideia do
`grilling`, de [mattpocock/skills](https://github.com/mattpocock/skills) (MIT). Nada dele foi copiado para cá.

## Teste de fumaça antes do pull request

`ACC smoke` sobe o app que a equipe construiu, chama as rotas e fotografa as telas ao lado dos protótipos: biblioteca
faltando, rota que a tela chama e não existe ou tela quebrada aparecem antes da mescla. O projeto diz como em
`.crew-chief/smoke.toml` (formato no README em inglês: `start` com `{port}`, `ready`, `env`, `routes`, `[[screen]]`
com `path`, `prototype` e `widths`, e o `preview` opcional, que publica a branch num ambiente real e imprime a URL
por último). A etapa local roda sempre; a de preview, quando há `preview`. O nome da pasta e o da branch entram num
comando de shell: com algo além de letras sem acento, números e `. _ / + @ -`, ou começando com `-`, essa etapa
reprova e nenhum comando de preview roda. Sem navegador da família Chromium as telas são puladas, não reprovadas.
Relatório (`smoke.html` lado a lado e `smoke.json`) na pasta das rodadas. Sem `smoke.toml`: sai 0 e avisa "não configurado".

## Licença

MIT. Veja [LICENSE](LICENSE) e [CHANGELOG.md](CHANGELOG.md).
