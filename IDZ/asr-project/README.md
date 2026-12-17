# Распознавание русской речи с помощью Vosk

Python 3.12.14, Vosk 0.3.45. Распакуйте архив и выполняйте команды
из папки, где находится asr.py. Установите зависимость:

    python -m pip install -r requirements.txt

Скачайте и распакуйте в эту папку модель
[vosk-model-small-ru-0.22](https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip).
SHA-256 архива модели:
`961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4`.

Распознавание одной записи:

    python asr.py --model vosk-model-small-ru-0.22 --wav data/5401806387754564938.wav

Повторение эксперимента:

    python asr.py --model vosk-model-small-ru-0.22 --manifest data/manifest.tsv --out repeat.json

После установки пакета и модели оба режима выполняются локально.
`results.json` содержит фактический результат исходного запуска.
`clean` — исходная запись, `noise` — та же запись с белым гауссовым
шумом при SNR 10 дБ. В JSON WER записан долей, например 0,2199
соответствует приблизительно 21,99 %. Поля S, D, I — замены,
удаления и вставки слов, N — число слов в эталоне.

Свой WAV должен быть в формате PCM 16 бит, 16 кГц, моно.
При необходимости преобразуйте его с помощью FFmpeg:

    ffmpeg -i input.wav -ac 1 -ar 16000 -c:a pcm_s16le output.wav

## Источник записей

FLEURS, Google Research, поднабор ru_ru/test, лицензия
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[Карточка корпуса и оригинальные данные](https://huggingface.co/datasets/google/fleurs).
Статья: Conneau et al., FLEURS: Few-shot Learning Evaluation of
Universal Representations of Speech, https://arxiv.org/abs/2205.12446.

Включена первая запись для каждого из первых 12 различных идентификаторов
предложений в порядке строк исходного data/ru_ru/test.tsv.
Оригинальные имена сохранены, WAV перекодированы в PCM 16 бит, 16 кГц,
моно с помощью FFmpeg 7.1.5. Эталоны взяты из третьего поля исходного TSV.
Шум добавляется внутри программы, зашумлённые WAV в архиве отсутствуют.
