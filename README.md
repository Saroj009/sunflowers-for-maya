# Sunflowers for Maya

A sunflower bouquet made only with Python and maths. Every petal, leaf and ribbon is
covered in tiny letters that spell "i love you maya", and the music is made from sine waves.

- `sunflowers.py` draws the film
- `music.py` writes the song
- `index.html` is the page that plays it

## Make it yourself

You need Python 3.10 or newer, ffmpeg and the DejaVu fonts.

```
pip install -r requirements.txt
python music.py
python sunflowers.py
```

To change the words, edit `MESSAGE` in `sunflowers.py`. The last word goes on its own big line.

The handwriting font is Great Vibes, under the SIL Open Font License (`fonts/OFL.txt`).
