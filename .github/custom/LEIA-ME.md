# Cliente personalizado

## Gerar o .exe
1. Edite `config.txt` (nome, servidor, chave, modo).
2. Troque as imagens em `.github/assets/`:
   - `icone.png`: icone do programa, de preferencia quadrado, 256x256 ou maior.
   - `logo.png`: logo da tela inicial, exibido em ate 300x60.
   - `logo_dark.png` (opcional): logo para o tema escuro.
3. Aba **Actions** > **Compilar cliente personalizado (Windows)** > **Run workflow**.
4. Ao terminar, baixe o arquivo em **Artifacts**, no fim da pagina.

Salvar `config.txt` ou as imagens na branch master tambem inicia o build.

## Senha fixa (opcional)
**Settings > Secrets and variables > Actions > New repository secret**, com o
nome `CUSTOM_PASSWORD` e pelo menos 12 caracteres. Sem o segredo, o programa usa
a senha temporaria mostrada na tela.

A mesma senha vale para todas as maquinas e o hash dela fica dentro do .exe.
Em repositorio publico, qualquer usuario logado no GitHub pode baixar o artefato.
Prefira definir uma senha diferente em cada maquina.

## O que ficou de fora
Driver de impressora remota, monitor virtual, modo privacidade por janela, MSI e
codecs de hardware. Video por software (VP8, VP9 e AV1) continua funcionando.

## Licenca
O RustDesk usa AGPL-3.0: quem recebe o .exe tem direito ao codigo-fonte
modificado. Mantenha o fork acessivel e os avisos de copyright.
