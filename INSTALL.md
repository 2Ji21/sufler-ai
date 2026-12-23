# Установка на чистом Windows

Понадобятся Windows 10 или 11 x64, Python 3.14 x64 и доступ на запись в папку приложения. Python установите с [официальной страницы для Windows](https://www.python.org/downloads/windows/). Для проверки используйте вымышленные реплики. Откройте PowerShell в папке `sufler-ai`.

## 1. Установите зависимости в отдельное окружение

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -B verify.py -v
.\.venv\Scripts\python.exe -B app.py
```

Если установщик предоставил команду `python` вместо `py`, проверьте `python --version` и используйте `python -m venv .venv`. Команды выполняются из папки проекта. После установки можно открывать **Запустить Суфлёр AI.cmd**. Папки соседних проектов не нужны.

## 2. Проверьте голос и распознавание

Установите русский голос через настройки речи Windows, если при озвучивании приложение сообщает, что голос отсутствует. В автономном режиме кнопка **Тестовый звонок** проверяет синтез внутри приложения. Для слышимой демонстрации в отдельном сеансе запустите `.\.venv\Scripts\python.exe app.py --demo --demo-audio`.

Для захвата речи загрузите [многоязычную Faster Whisper Small](https://huggingface.co/Systran/faster-whisper-small).

```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir='whisper-small', allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.txt'])"
```

Локальная модель автоматически обнаруживается в `whisper-small`. Для другой папки укажите её в настройках. Кнопка **Слушать** захватывает звук устройства вывода Windows по умолчанию. При тесте воспроизводите только учебное аудио.

## 3. Подключите LM Studio

Установите [LM Studio](https://lmstudio.ai/download), загрузите доступную диалоговую модель, например Qwen3 8B, и запустите [локальный сервер](https://lmstudio.ai/docs/developer/core/server) на `127.0.0.1:1234`. Откройте интеллектуальный режим и введите «Мой учебный город Бумажный Мыс». Доступный черновик появится под сценарной подсказкой. Для отдельного тестового порта запустите приложение с `--lm-port 12349`.

## 4. Подключите VB-CABLE

Установите [VB-CABLE](https://vb-audio.com/Cable/) по инструкции поставщика. В настройках «Суфлёра AI» выберите **VB-CABLE · CABLE Input**. Отключите другие приложения от виртуального кабеля на время проверки. Команда ниже отправляет два искусственных тона в `CABLE Input`, считывает `CABLE Output` и сверяет частоты.

```powershell
.\.venv\Scripts\python.exe -B verify_cable.py
.\.venv\Scripts\python.exe -B verify_layout.py
```

Автономные звонки обслуживает локальный симулятор. Учебные результаты сохраняются в `demo-results.sqlite3` внутри папки проекта.
