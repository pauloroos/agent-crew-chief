# Tutorial: sua primeira execução do ACC

[English](tutorial.md) · **Português**

Este passo a passo roda o ACC v0.20.0 de ponta a ponta no `examples/hello-crew`,
um projeto Python minúsculo que vem com o ACC. Ele tem dois módulos
independentes, cada um com o seu teste:

```text
src/hello_crew/greet.py   greet("crew") -> "Hello, crew!"      tests/test_greet.py
src/hello_crew/cli.py     main(["crew"]) imprime a saudação     tests/test_cli.py
```

Você vai colar um pedido fixo que pede spec e se divide em duas trilhas
paralelas, uma por módulo, e depois conferir o resultado com comandos cuja
saída você já sabe de antemão. Um segundo pedido, pequeno, mostra o caminho
sem spec.

## O que você precisa

- Python 3.11+ com `pytest` (`python -m pip install pytest`) e git 2.28+.
- Um CLI coordenador: Claude Code, Codex ou OpenCode, com login feito.
- Pelo menos um CLI de worker (`claude`, `codex` ou `opencode`), com login
  feito. Pode ser o mesmo do coordenador.
- Opcional: o [Orca](https://github.com/stablyai/orca) rodando, para o modo Orca.
- Opcional: o GitHub CLI `gh`, já logado, para ver um pull request de verdade.

Os comandos são os mesmos no bash e no PowerShell, a não ser quando aparecem
dois blocos. Num Linux ou macOS sem o comando `python`, digite `python3` onde esta
página diz `python`.

## 1. Crie um projeto de rascunho

Copie o exemplo para **fora** do checkout do ACC. Dentro dele, as trilhas e as
branches `acc/*` cairiam no próprio repositório do ACC.

```bash
git clone --branch v0.20.0 https://github.com/pauloroos/agent-crew-chief ~/acc
mkdir -p ~/scratch && cp -R ~/acc/examples/hello-crew ~/scratch/hello-crew
cd ~/scratch/hello-crew
git init -b main
git add . && git commit -m "Start hello-crew"
python3 -m pytest -q
```

```powershell
git clone --branch v0.20.0 https://github.com/pauloroos/agent-crew-chief $HOME\acc
New-Item -ItemType Directory -Force $HOME\scratch | Out-Null
Copy-Item -Recurse $HOME\acc\examples\hello-crew $HOME\scratch\hello-crew
Set-Location $HOME\scratch\hello-crew
git init -b main
git add .; git commit -m "Start hello-crew"
python -m pytest -q
```

Esperado: `3 passed`.

## 2. Instale o ACC com o kit

Instale e faça commit dos arquivos instalados, para todo worktree de trilha
ter as skills também.

```bash
python3 ~/acc/install.py .
git add . && git commit -m "Install ACC"
alias ACC='python3 -I .agents/skills/crew-chief/scripts/crew-chief.py'
ACC score --kind code
```

```powershell
python $HOME\acc\install.py .
git add .; git commit -m "Install ACC"
function ACC { python -I .agents/skills/crew-chief/scripts/crew-chief.py @args }
ACC score --kind code
```

O instalador imprime uma linha por cópia (`copied skill to .claude/skills/crew-chief`,
...) e o trecho que pôs no `AGENTS.md` e no `CLAUDE.md`. O `ACC score` imprime
`No graded jobs yet.` numa máquina que nunca rodou o ACC, ou o seu placar atual.

**Opcional, para ver um pull request de verdade:** dê ao projeto um
repositório de rascunho no GitHub agora, antes da execução (usa o login do
`gh` que você já tem).

```bash
gh repo create hello-crew-scratch --private --source . --push
```

Sem remoto, a execução para na branch local com o merge feito. Os dois jeitos
servem.

## 3. Abra o chefe de equipe

Aqui você mesmo abre o chefe, então o modelo é escolha sua: use um forte no seu
CLI. O chefe despacha pilotos diretamente.

Só o `ACC launch --crew` precisa do [chief.toml](../README.pt-BR.md#autorize-o-chefe).
Para ver essa conferência, simule o retorno `[]` do verificador em ambiente de teste.
Espere um aviso e `<id>.retry.json`, sem chamada ao agente até voltar uma rota verificada.

- **Modo Orca:** adicione `~/scratch/hello-crew` ao Orca e abra um terminal do
  projeto no Orca. Ali, `orca status --json` deve mostrar o Orca rodando.
- **Modo em segundo plano:** qualquer terminal (ou o VS Code), em `~/scratch/hello-crew`.
  Se o Orca estiver rodando e você quiser o modo em segundo plano mesmo assim, ponha
  "Sem Orca." no pedido.

Abra o seu CLI ali: `claude`, `codex` ou `opencode`.

## 4. Cole o pedido

Cole exatamente isto:

```text
ACC, adiciona duas funcionalidades ao hello-crew.

1. greet: greet(name, lang="en") ganha a opção lang. lang="en" continua
   "Hello, <name>!"; lang="pt" devolve "Olá, <name>!". Mude só
   src/hello_crew/greet.py e tests/test_greet.py.
2. cli: uma flag --shout imprime a saudação em maiúsculas, então
   main(["--shout", "crew"]) imprime "HELLO, CREW!". Sem a flag a saída
   continua igual. Mude só src/hello_crew/cli.py e tests/test_cli.py.

As duas mudanças são independentes: cada uma mexe só no seu módulo e no seu
arquivo de teste, então rode como duas trilhas paralelas, uma por módulo. Cada
trilha adiciona testes para a sua mudança, e python -m pytest tem que passar.
Se o repositório não tiver remoto, pare na branch local com o merge feito.
```

O ritmo padrão é race (teto included). Pilotos gratuitos exigem permissão,
baixo risco e teste objetivo. Um card pronto no Plane com escopo e critérios de
aceite pula a aprovação abaixo. Este exemplo começa com um pedido comum.

## 5. A entrevista, a spec e a única parada

O chefe de equipe procura sozinho no código tudo o que dá para achar lá. O pedido ainda deixa
decisões reais em aberto, então ele pergunta essas antes, cada uma com a resposta que
recomenda. **Exemplo** (a redação no seu vai mudar):

```text
Antes de escrever a spec, duas perguntas:
1. greet(name, lang="xx") com um idioma desconhecido: levanta ValueError? Recomendo que sim: cair
   para o inglês esconderia um erro de digitação no idioma.
2. O --shout vale dos dois lados do nome ("--shout crew" e "crew --shout")? Recomendo que sim:
   é comum lembrar da flag só no fim.
```

Responda `sim` para aceitar as duas, ou mude uma: `1. Cai para o inglês. 2. Sim.` Uma pergunta
que depende da sua resposta vem na rodada seguinte (até 3 rodadas, até 5 perguntas em cada).
Ou responda `decide por mim`: aí o chefe de equipe não pergunta mais nada. Nos dois casos, o que
ele supôs fica no `spec.md`, em Assumptions.

Depois ele escreve a spec numa branch nova `acc/<slug>` e faz commit dela.
**Exemplo** de `specs/001-greet-lang-and-shout/tasks.md`:

```markdown
# Tasks: greet lang e cli --shout

## Phase 3: User Story 1 (P1)
- [ ] T001 [P] [US1] Adicionar lang ("en", "pt"; desconhecido levanta ValueError) ao greet() em src/hello_crew/greet.py, testes em tests/test_greet.py
- [ ] T002 [P] [US2] Adicionar --shout (saída em maiúsculas) ao main() em src/hello_crew/cli.py, testes em tests/test_cli.py
```

O `spec.md` fica ao lado (o que o usuário quer, histórias, requisitos,
"pronto quando"). O `plan.md` costuma não aparecer aqui: o desenho é óbvio.

Aí vem a **única parada** da execução. Ela mostra o que o chefe supôs e cada job com
o seu **risco** e o **ritmo**, as trilhas e os modelos. **Exemplo:**

```text
Spec: specs/001-greet-lang-and-shout/ (commit em acc/greet-lang-and-shout)
Ritmo: race
Suposições: --lang não é uma flag da linha de comando, só uma opção do greet()
Trilhas, em paralelo:
  greet  T001  code  normal  opencode:<modelo>  included  verificação: pytest tests/test_greet.py
  cli    T002  code  normal  codex:<modelo>     included  verificação: pytest tests/test_cli.py
Aprova, e eu rodo as duas trilhas até o fim.
```

Responda `aprovado`. Daqui em diante o chefe de equipe não para até o relatório.

## 6. Acompanhe as trilhas

Acompanhe o chefe despachando greet e cli diretamente em worktrees separados.
Até quatro trilhas independentes podem rodar juntas. Alterações no mesmo contrato,
migração compartilhada ou tarefas dependentes seguem em série mesmo em arquivos distintos.

Com o Orca, abra a worktree da trilha (`<slug>-greet`, `<slug>-cli`) no aplicativo. Sem ele,
procure em `../<repo>-acc-logs/` por `acc-<slug>-<trilha>-<tarefa>-driver`. No launcher também há `ACC runs <id>`.
Espere um relatório final por piloto com SHA, comando de teste, resultado e pendência.

## 7. Revisão e notas

Quando um piloto termina, o chefe lê os commits dele, roda ele
mesmo a verificação e registra a nota. Você vai ver linhas assim:

```text
recorded opencode:<modelo> code pass 88
```

Veja o placar e a próxima escolha:

```text
ACC score --kind code
ACC pick --kind code
```

Veja as mesmas notas numa página:

```text
ACC board --open
```

Ele escreve `~/.crew-chief/board.html`, mostra o caminho e um resumo, e abre a página:

```text
2 delivered, 100% ready the first time (2 of 2), 0.0 returns per job, 0 by a free model
```

"Ready the first time" (prontos de primeira) vem do `--returns`, que o chefe grava em cada nota:
quantas vezes ele devolveu o trabalho depois que o piloto disse que estava pronto. Daqui em diante
cada nota nova reescreve a página; recarregue no navegador. `ACC board --demo` mostra a página
cheia, com dados de exemplo.

Depois da primeira execução cada modelo tem `n` 1, então o `pick` acrescenta
`- not proven yet, try another too`: um modelo precisa de score 70 ou mais em
2 jobs para ficar "provado". Quando o `~/.crew-chief/models.toml` lista
modelos ainda não usados, o `score` acrescenta uma linha recolhida:

```text
not tried yet (N): opencode:provider/model-a, codex:model-b, ...
```

Opcional: declare os modelos que você tem em `~/.crew-chief/models.toml` (veja
`examples/models.toml`) e rode `ACC models`. Daí em diante o `pick` escolhe só
entre eles.

## 8. Entrega

O chefe de equipe faz o merge das duas trilhas em `acc/<slug>` com `--no-ff`,
roda `python -m pytest`, e então:

- **com o remoto de rascunho:** envia `acc/<slug>` e abre um pull request.
  `gh pr view --web` abre o PR. O merge ou o fechamento é seu.
- **sem remoto:** para na branch local `acc/<slug>` com o merge feito.

Se você abriu a rodada com `ACC launch`, ou se ela deixou pasta de logs (o modo em segundo plano
deixa), ele roda `ACC summary --job <slug>` (com `--pr <url>` quando houver PR) depois da última
nota e antes de limpar, que acrescenta uma linha sobre a rodada em
`~/.crew-chief/jobs/<máquina>/<AAAA-MM>.jsonl`: horários, modelos com nota,
vereditos dos fiscais e contagem de erros, nunca texto de log. Depois remove
os worktrees das trilhas, as branches e `../hello-crew-acc-logs/`.

O relatório final lista cada job com risco, ritmo, modelo, tentativas, notas
dos fiscais, resultado, notas dos pilotos e qualquer pendência. Termina com a última
linha do `ACC board`.

## 9. Funcionou?

Ponha o slug com o nome da branch do relatório (aqui, o do exemplo):

```bash
SLUG=greet-lang-and-shout
```

```powershell
$SLUG = "greet-lang-and-shout"
```

| Comando | Saída esperada |
| --- | --- |
| `git log --oneline --first-parent "main..acc/$SLUG"` | 3 linhas: duas `Merge branch 'acc/<slug>-…'` e, embaixo, o commit da spec. Sem `--first-parent` aparecem também os commits dos workers. |
| `git ls-tree -r --name-only "acc/$SLUG" specs` | `specs/001-<slug>/spec.md` e `specs/001-<slug>/tasks.md` |
| `git diff --stat main "acc/$SLUG"` | os dois arquivos da spec, `greet.py`, `cli.py`, `test_greet.py`, `test_cli.py`; mais nada |
| `git branch --list "acc/*"` | uma linha: `acc/<slug>` (com `*` se for a branch atual); nenhuma branch de trilha, a não ser uma cuja pasta o relatório diz estar presa por outro programa |
| `git worktree list` | uma linha: a pasta do projeto; uma pasta de trilha presa aparece como `prunable` até você removê-la (veja abaixo) |
| `ACC score --kind code` | os modelos usados, `last` = data de hoje (UTC), `n` com um a mais por job |
| `git ls-remote origin "refs/heads/acc/*"` | uma linha terminando em `refs/heads/acc/<slug>`; nenhuma branch de trilha (workers nunca fazem push). Pule se não tiver remoto. |
| `python -m pytest -q` (em `acc/<slug>`) | `N passed`, N ≥ 5, nenhuma falha |
| `ls .claude/skills` | `crew-chief`, `ponytail`, `ponytail-review`, `systematic-debugging`, `test-driven-development`, `verification-before-completion` |
| `ls .claude/skills/*/.installed-by-agent-crew-chief` | 5 caminhos, um por pasta do kit (a `crew-chief` é a skill do próprio ACC e não tem) |

No PowerShell, os dois últimos ficam:

```powershell
(Get-ChildItem .claude\skills).Name
(Get-ChildItem .claude\skills\*\.installed-by-agent-crew-chief -Force).Directory.Name
```

No Windows, uma pasta "aberta em outro programa" pode travar a limpeza da trilha
(um processo que sobrou do worker, muitas vezes um servidor MCP, segura a
pasta): o chefe de equipe deixa a pasta e avisa. Quando esse processo terminar
(ou depois de reiniciar), apague essa pasta e rode `git worktree prune` e
`git branch -D acc/<slug>-<lane>`.

## 10. Um pedido pequeno, sem spec

Volte para a `main` e abra uma sessão nova do chefe de equipe:

```text
git switch main
```

Cole:

```text
ACC, faz o greet() tirar os espaços em volta do nome, para greet("  crew ")
devolver "Hello, crew!". Mude só src/hello_crew/greet.py e tests/test_greet.py.
Se o repositório não tiver remoto, pare na branch local com o merge feito.
```

Um job, uma área de arquivos, nenhuma dúvida: sem entrevista, sem arquivos de
spec e sem parada para aprovar. O chefe despacha um piloto. Ponha em
`SLUG2` o nome da branch nova, e então:

| Comando | Saída esperada |
| --- | --- |
| `git log --oneline --first-parent "main..acc/$SLUG2"` | 1 linha: o merge da trilha; nenhum commit de spec |
| `git diff --stat main "acc/$SLUG2"` | só `greet.py` e `test_greet.py`; nada em `specs/` |
| `ACC score --kind code` | o modelo usado com `n` um a mais e `last` de hoje |

Para forçar esse caminho num pedido maior, diga "sem spec" (ou "run directly").

## 11. Uma tarefa de risco

Para uma migração das saudações salvas, peça um teste que comprove a preservação
dos dados existentes. Só risco alto (autenticação, dinheiro, dados ou concorrência)
recebe um piloto forte e um fiscal independente de outra família. Se o fiscal
encontrar uma saudação perdida, o chefe reproduz a falha e pede um pit stop sobre
o trabalho existente. Confira o teste e o trecho de risco alterado. É o mesmo trabalho,
então recebe uma nota só, com `--returns 1` e o motivo no `--cause`.

Cabe uma correção por tentativa e um Relay por tarefa. Experimente
`ACC pick --kind code --max-cost included --exclude opencode:provider/model-a --json`
excluindo cada modelo que falhou. Uma lista vazia retorna código 1. Mantenha o teto.
Antes de reset ou limpeza, confira se o despacho anterior terminou, a base está
correta e o worktree é exclusivo. Na dúvida, preserve o worktree.

## 12. Duas máquinas (opcional)

Compartilhe o ledger entre máquinas por um repositório git privado. Em cada
máquina, uma vez só:

```text
ACC sync --init git@github.com:<voce>/crew-chief-ledger.git
```

Depois, no início de um pedido e no fim, depois da última nota e do `ACC summary`, se houver:

```text
ACC sync
```

Para fundir um arquivo de ledger copiado de outra máquina à mão:

```text
ACC merge <arquivo>
```

Só o ledger é compartilhado; specs, branches e worktrees ficam locais.

## Limpeza

Apague `~/scratch/hello-crew` e, se você criou, o repositório
`hello-crew-scratch` no GitHub. As notas ficam em `~/.crew-chief/ledger.jsonl`;
é para isso que elas servem.
