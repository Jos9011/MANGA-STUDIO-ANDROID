# 📱 Manga Studio Mobile — Aplicativo Android (APK)

[![Compilar APK](https://github.com/Jos9011/MANGA-STUDIO-ANDROID/actions/workflows/build-apk.yml/badge.svg)](https://github.com/Jos9011/MANGA-STUDIO-ANDROID/actions/workflows/build-apk.yml)
[![Download APK](https://img.shields.io/badge/Download-APK%20Android-brightgreen.svg?logo=android)](https://github.com/Jos9011/MANGA-STUDIO-ANDROID/releases)

Versão nativa independente do **Manga Studio** empacotada em um único arquivo `.apk` para smartphones Android, permitindo traduzir, limpar balões e diagramar mangás diretamente pelo celular sem depender do Google Colab ou de um computador ligado.

---

## ⚡ Arquitetura Mobile (Sem Dependência de Colab)

Para rodar suavemente em qualquer smartphone moderno sem drenar bateria e sem sobrecarregar a memória RAM:

1. **Cérebro de Tradução na Nuvem (Zero RAM no Celular):**
   - Utiliza as chaves de API do **Google Gemini Vision** e **Groq** para ler os balões japoneses e traduzir em menos de 1 segundo.
   - A regra de IA local pesada (Ollama 8GB) foi desativada por padrão nesta versão mobile.
2. **Motor de Processamento Local (ARM64 Nativo):**
   - Limpeza de balões (Inpainting com OpenCV) e renderização tipográfica (Pillow com fontes TTF) rodam diretamente no processador do celular através do **Chaquopy** (Python 3.11 embutido).
3. **Ficha da Obra + Líder do Capítulo (v1.0.12):**
   - Antes de cada capítulo, a ficha da obra (nomes em PT-BR e gênero dos personagens) vai junto para a IA Vision, para nomes e gêneros ficarem iguais em todos os capítulos.
   - No fim do capítulo, o Líder lê as falas originais e acrescenta à ficha os personagens e termos novos. A ficha fica em `.fichas_obra/<nome da obra>.json` na pasta que contém os capítulos (mesmo formato do PC/Colab).
   - Desligar: `"ficha_obra": false` nas configurações (ou só o Líder: `"lider_capitulo": false`).
4. **Busca na Biblioteca (v1.0.13):**
   - Campo fixo no topo da aba Biblioteca: procura nas obras traduzidas e nas originais, ignorando maiúsculas, acentos e pontuação, com as palavras em qualquer ordem ("gal kuro", "toshiue ch1"). Mostra quantas obras foram encontradas e tem ✕ para limpar.
6. **Tradução com contexto (v1.0.15):** cada página leva as últimas falas já traduzidas das páginas anteriores; quando todas as IAs ficam sem cota, a página espera a cota renovar em vez de ficar no original (Configurações > Tradução).
5. **Google Drive dentro do app (v1.0.14):**
   - Na Biblioteca, "Conectar Google Drive" faz login com a sua conta Google (permissão só de leitura) e lista a pasta `MANGAS` do seu Drive.
   - "⬇️ Baixar" copia a obra (pasta de imagens ou `.zip/.cbz`) para `/sdcard/MANGAS`, pronta para traduzir.
   - Exige a chave fixa do APK e um cliente OAuth Android no Google Cloud (veja `CONTEXTO_PROJETO.md`).
7. **Visual novo e colorização no celular (v1.0.16, sistema v0.8.4):**
   - Mesmo visual do PC v0.8.4 (Traduzir, Biblioteca, Cotas, Regras e Ajustes), sem a IA local, que exige uma placa de vídeo de PC.
   - "Colorir páginas" ou "Só colorir": o modelo ONNX (58 MB, baixado no primeiro uso) roda no ONNX Runtime para Android, e as técnicas de cor do PC (pele natural, retícula lisa, uma cor por peça) foram reescritas em NumPy (`mobile_color_merge.py`).
8. **Revisor e texto dentro do balão (v1.0.17, sistema v0.8.12):**
   - Antes de escrever o texto, o app confere a página limpa e desloca o bloco (ou refaz a quebra) para nenhuma linha encostar no contorno do balão nem sair da página (`layout_guard.py`, o mesmo do PC).
   - Revisor por página: balões com japonês na tradução, recusa da IA, fala longa demais, nome fora da Ficha ou gênero trocado passam por uma segunda IA; a correção só entra se resolver sem criar outro problema (até 30 balões por capítulo; liga/desliga em Configurações > Tradução).
   - Sem rede ou com o servidor da IA fora do ar, a página espera 1 minuto e tenta de novo (até 3 vezes) em vez de ficar no original.
   - O leitor offline é sempre gerado pelo app e só serve imagens.
   - Ainda não veio do PC: envio ao NebulaFTP/SFTP (precisa de bibliotecas nativas que o app ainda não empacota).
9. **Leitor Integrado & Exportação em .CBZ:**
   - Cria automaticamente um pacote `.cbz` e um leitor HTML offline na pasta `MANGAS [PT-BR]` para visualização direta no Tachiyomi, Mihon ou pelo próprio aplicativo.

---

## 📥 Como Baixar e Instalar no Celular

1. Acesse a aba **[Releases](https://github.com/Jos9011/MANGA-STUDIO-ANDROID/releases)** deste repositório pelo celular.
2. Baixe o arquivo **`app-debug.apk`** da release mais recente.
3. Toque no arquivo baixado e confirme a instalação (se o Android solicitar, permita a instalação a partir do navegador).
4. Abra o aplicativo **Manga Studio**.
5. No ícone de engrenagem (⚙️), insira sua chave gratuita do **Google Gemini Vision** (`AIza...`).
6. Escolha a pasta com o mangá e toque em **"Iniciar Tradução"**!

---

## 🛠️ Estrutura do Projeto

```
MANGA-STUDIO-ANDROID/
├── app/
│   ├── src/main/java/com/mangastudio/mobile/  # Código nativo Kotlin (WebView, Service, Permissões)
│   ├── src/main/python/                      # Motor Python embutido (Flask, OpenCV, Tradutor)
│   └── src/main/res/                         # Layouts, temas escuros e ícones Android
├── .github/workflows/build-apk.yml           # Compilação e geração automática do APK via GitHub Actions
└── build.gradle                              # Configuração de compilação Gradle + Chaquopy
```

---

## 🔒 Repositório e Isolamento

Este repositório foi criado especificamente para a versão **Mobile APK**, mantendo o sistema clássico para PC e Google Colab salvo e intacto no repositório principal:
👉 [SKILL-TRADUCAO-MANGA](https://github.com/Jos9011/SKILL-TRADUCAO-MANGA)
