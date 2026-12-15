# 🤖 Hoody Bot

Bot para Discord com comandos de moderação, música, entretenimento e informações, acompanhado de um site responsivo para apresentação e consulta dos comandos.

**Versão:** `2.2.2`

<p align="center">
  <img src="bot/images/Banner%26Avatar.png" alt="Banner do Hoody Bot" width="720">
</p>

## 🌐 Site

🔗 **Acesse o projeto:** [Hoody Bot](https://gabriel-silira.github.io/hoody-bot/site/)

No site é possível conhecer o bot, consultar seus 21 comandos e acessar o fluxo de adição ao Discord.

---

## ✨ Funcionalidades

- **Comandos de barra:** interação pelo menu de comandos do Discord.
- **Moderação** com banimento, desbanimento, expulsão e timeout.
- **Entretenimento:** saudação, cara ou coroa, dados e piadas aleatórias.
- **Informações:** ajuda, latência, data, hora e dados do bot.
- **Música** com listas do YouTube e Spotify, anexos de áudio e fila por servidor.
- **Components V2** nos 21 comandos de barra, com painéis de ajuda, música, moderação, entretenimento e informações.
- **Site responsivo:** páginas de apresentação e comandos adaptadas para desktop, tablet e celular.
- **Busca de comandos:** filtro por nome, descrição ou categoria diretamente no site.

---

## 🛡️ Comandos de moderação

| Comando    | Descrição                                          | Exemplo                       |
| ---------- | -------------------------------------------------- | ----------------------------- |
| `/ban`     | Bane um membro e registra o motivo informado.      | `/ban member:@usuário reason:ameaças` |
| `/unban`   | Remove o banimento de um usuário.                  | `/unban user:@usuário reason:recurso aceito`      |
| `/kick`    | Expulsa um membro sem aplicar banimento.           | `/kick member:@usuário reason:ofensas`       |
| `/timeout` | Aplica um timeout ou o remove com `minutes:0`. | `/timeout member:@usuário minutes:10 reason:ofensas` |

Os comandos de moderação verificam as permissões correspondentes do membro que executa a ação. O cargo do Hoody também precisa estar acima do cargo do membro moderado e possuir as permissões necessárias.

O Hoody pede confirmação privada para `/ban`, `/unban`, `/kick` e `/timeout`. Só quem fez o pedido pode confirmar ou cancelar em até 60 segundos. Se a ação for concluída, o bot publica o resultado e o motivo no canal. O banimento apaga as mensagens do membro das últimas 24 horas. O timeout pode durar até 40.320 minutos (28 dias).

## 🎧 Comandos de música

| Comando | Uso |
| --- | --- |
| `/join` | Entra no seu canal de voz. |
| `/music` | Entra automaticamente e toca ou enfileira músicas e listas. |
| `/leave` | Para a música, limpa a fila e desconecta o Hoody. |

Entre em um canal de voz comum e envie `/music song:lofi` ou cole um link do YouTube ou de uma faixa pública do Spotify no campo `song`. Para anexar um MP3, OGG, WAV, M4A ou FLAC, use o campo `file`.

Use apenas um campo por pedido. Para importar uma lista, selecione `playlist` e cole o link.

- `/music playlist:https://www.youtube.com/playlist?list=PLzH6n4zXuckpfMu_4Ff8E7Z1behQks5ba`
- `/music playlist:https://open.spotify.com/playlist/37i9dQZEVXbMDoHDwVN2tF`

O Hoody mantém a ordem e as repetições. Se já existe uma música tocando, as novas entram no fim da fila. Caso contrário, a primeira disponível começa a tocar. Durante a reprodução, o bot prepara o link da próxima faixa e pula músicas indisponíveis. Álbuns, mixes automáticos, transmissões ao vivo e vídeos privados não são suportados.

Para links do Spotify, o Hoody procura a gravação no YouTube pelo título e pelo artista. O painel identifica as duas fontes. A gravação encontrada pode ser diferente da original.

**Limite de 100 músicas por lista** — O Hoody aceita apenas listas públicas do Spotify e do YouTube. Ele considera as primeiras 100 faixas de cada pedido e pula as indisponíveis. A fila do servidor pode somar vários pedidos. Não é preciso configurar um aplicativo do Spotify nem fazer login.

Antes de publicar o bot, confira os [níveis de acesso](https://developer.spotify.com/personal/documentation/web-api/concepts/access-tiers) e a [política do Spotify, seção III](https://developer.spotify.com/policy). O uso de metadados do Spotify com áudio de outro serviço está sujeito às proibições dessa seção.

Quem estiver no mesmo canal de voz pode pausar, retomar, voltar ou avançar 10 segundos, repetir a faixa atual e trocar de música. O painel atualiza a posição a cada segundo durante a reprodução e logo após cada salto. Quando a duração está disponível, a barra de progresso aparece abaixo do tempo e ocupa a largura interna do painel. Dê ao Hoody a permissão **Anexar arquivos** para exibir a barra gráfica. Sem essa permissão, o bot exibe uma barra de texto. O tempo e a barra ficam parados durante a pausa.

Peça outra faixa com `/music` para adicioná-la à fila. O painel mostra as três próximas. O botão **📋 Fila** abre a lista em uma resposta privada com 25 faixas por página. A fila fica em memória por servidor. Use `/join` para recuperar o painel se a mensagem for apagada.

O Hoody lê anexos pelo Discord e guarda uma cópia temporária para permitir saltos e repetições. O arquivo é removido quando a faixa sai da reprodução, da fila e do histórico. O histórico é limpo ao terminar a fila ou usar `/leave`.

O `/join` confirma a conexão após verificar se a sessão de áudio está pronta. O projeto fixa `discord.py 2.7.1` e `davey 0.1.7` por causa de uma [incompatibilidade com o davey 0.2](https://github.com/Rapptz/discord.py/issues/10549). Ao atualizar as dependências, reinicie o processo do bot para carregar as novas versões. Se o avatar ficar verde sem som, confira o volume individual do Hoody e a saída de áudio nas configurações do Discord.

## 🎮 Comandos de entretenimento

| Comando   | Descrição                                                    |
| --------- | ------------------------------------------------------------ |
| `/hoody`  | Envia uma saudação usando o nome de quem executou o comando. |
| `/coinflip`  | Sorteia entre cara e coroa.                                  |
| `/d6`     | Rola um dado de seis lados.                                  |
| `/d20`    | Rola um dado de vinte lados.                                 |
| `/d100`   | Rola um dado de cem lados.                                   |
| `/piadas` | **Exclusivo do Hoody** · Conta uma piada aleatória da nossa coleção. |

O `/coinflip` sorteia uma das duas animações da moeda do Hoody. A cara mostra o capuz e o rosto. A coroa traz as espadas cruzadas.

Nos dados, o giro termina com o número sorteado em prata no centro da face. No `/d6`, cada número tem um ângulo final diferente. O `/d20` e o `/d100` usam um modelo de animação por dado e aplicam os números a cada jogada.

Os dados e a moeda mostram o número da jogada, mesmo quando o resultado se repete. Sem a permissão **Anexar arquivos**, o Hoody mostra o resultado em texto.

Quem usou o comando pode jogar de novo, rolar o dado ou pedir outra piada na mesma mensagem. Os botões de interação ficam disponíveis por cinco minutos de inatividade. Os links continuam disponíveis.

## ℹ️ Comandos de informação

| Comando       | Descrição                                                              |
| ------------- | ---------------------------------------------------------------------- |
| `/help`       | Lista os comandos por categoria. O botão **Detalhes** abre as instruções em privado. |
| `/dev`        | Mostra o desenvolvedor e os links do GitHub e do Instagram.            |
| `/site`       | Envia o endereço do site do projeto.                                   |
| `/servers` | Mostra em quantos servidores o bot está presente.                      |
| `/info`      | Envia uma informação aleatória sobre o Hoody.                          |
| `/ping`       | Mostra a latência atual do bot em milissegundos.                       |
| `/date`       | Mostra a data e o dia da semana em Brasília.                           |
| `/time`       | Atualiza o horário de Brasília na mesma mensagem por cinco minutos.    |

O relógio tenta atualizar a cada segundo. Cada canal pode ter um relógio ativo por vez. Ao terminar, o painel mostra o último horário registrado e a indicação **Concluído**.

Os símbolos do GitHub e do Instagram usam os glifos de [Font Awesome Free 6.7.2 Brands](https://github.com/FortAwesome/Font-Awesome/tree/6.7.2), da Fonticons, Inc., com cores e fundos adaptados. [Licença do Font Awesome](https://fontawesome.com/license/free). Ao iniciar, o Hoody reutiliza os emojis da aplicação ou cria os dois ícones quando faltam.

### Resumo

| Categoria      | Quantidade |
| -------------- | ---------: |
| Moderação      |          4 |
| Música         |          3 |
| Entretenimento |          6 |
| Informação     |          8 |
| **Total**      |     **21** |

---

## 🛠️ Tecnologias utilizadas

| Tecnologia    | Aplicação                                               |
| ------------- | ------------------------------------------------------- |
| Python        | Lógica e execução do bot                                |
| discord.py    | Integração com a API do Discord e comandos de aplicação |
| python-dotenv | Leitura segura do token pelo arquivo de ambiente        |
| HTML5         | Estrutura das páginas do site                           |
| CSS3          | Identidade visual, layout e responsividade              |
| JavaScript    | Menu móvel, busca e comportamentos da interface         |
| GitHub Pages  | Publicação do site estático                             |

---

## 🚀 Executando o bot localmente

### Pré-requisitos

- Python 3.12 e Node.js 22 ou superior no PATH para a extração do YouTube.
- O bot usa o FFmpeg do sistema ou o binário incluído pelo `imageio-ffmpeg` nas plataformas compatíveis.
- Uma aplicação e um bot configurados no [Discord Developer Portal](https://discord.com/developers/applications).
- Ative os intents de membros, presenças e conteúdo de mensagens no Developer Portal para a configuração atual.
- Conceda ao Hoody as permissões de ver o canal, enviar mensagens, conectar e falar. Para moderação, confira as permissões de banir, expulsar e moderar membros e a posição do cargo do Hoody.

### Instalação

1. Clone o repositório:

   ```bash
   git clone https://github.com/gabriel-silira/hoody-bot.git
   cd hoody-bot
   ```

2. Crie e ative um ambiente virtual:

   ```bash
   python -m venv .venv
   ```

   No Windows:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

3. Instale as dependências:

   ```bash
   python -m pip install -r bot/requirements.txt
   ```

4. Crie um arquivo `bot/.env`:

   ```env
   TOKEN=seu_token_do_discord
   ```

5. Execute os testes locais sem conexão ao Discord.

   ```bash
   python -m unittest discover -s bot -v
   ```

6. Inicie o bot para sincronizar os comandos no Discord.

   ```bash
   python bot/hoodybot.py
   ```

> Nunca publique o token do bot. Caso ele seja exposto, gere um novo token imediatamente no Discord Developer Portal.

---

## 📂 Estrutura do projeto

```text
hoody-bot/
├── bot/
│   ├── images/
│   │   ├── Avatar.png
│   │   ├── Banner&Avatar.png
│   │   ├── github.png
│   │   └── instagram.png
│   ├── audio.py
│   ├── cartoes.py
│   ├── moderacao.py
│   ├── musica.py
│   ├── playlists.py
│   ├── paineis.py
│   ├── relogio.py
│   ├── requirements.txt
│   ├── test_hoody.py
│   ├── hoodybot.py
│   ├── infos.py
│   └── piadas.py
├── site/
│   ├── images/
│   ├── script/
│   │   └── script.js
│   ├── style/
│   │   ├── comandos.css
│   │   ├── responsive.css
│   │   └── style.css
│   ├── comandos.html
│   └── index.html
└── README.md
```

### Organização dos arquivos

- **`bot/hoodybot.py`** — inicialização do bot e definição dos comandos.
- **`bot/infos.py`** — informações aleatórias utilizadas pelo comando `/info`.
- **`bot/piadas.py`** — coleção utilizada pelo comando `/piadas`.
- **`site/index.html`** — página inicial e apresentação do Hoody.
- **`site/comandos.html`** — catálogo pesquisável dos 21 comandos.
- **`site/style/`** — estilos compartilhados, página de comandos e responsividade.
- **`site/script/script.js`** — menu móvel, busca de comandos e atualização do ano.
- **`site/images/`** — avatar e fundos utilizados no site.

---

## 🎯 Objetivo do projeto

O Hoody Bot foi desenvolvido para reunir recursos comuns de administração e interação em uma experiência simples dentro do Discord. O projeto também demonstra integração com a API do Discord, organização de comandos de aplicação e desenvolvimento de uma interface web responsiva para documentação e apresentação do bot.

---

**Desenvolvido por [Gabriel Silira](https://github.com/gabriel-silira) — SLRDev**
