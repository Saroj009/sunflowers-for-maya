// Original music for the night sky, played live from simple waves. No recordings.
// Pads drift under the stars she touches; the last star starts a slow song in G.
{
  const NAMES = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
  const hz = n => 440 * 2 ** ((NAMES[n[0]] + (n[1] === "#" ? 1 : 0) + 12 * (+n.at(-1) + 1) - 69) / 12);
  const BEAT = 0.8, BAR = BEAT * 4;

  const DRIFT = ["G2 D3 B3 D4", "E2 B2 G3 D4", "C3 G3 B3 E4", "D3 A3 B3 E4"];
  // each bar of the song: bass, broken chord, then the tune as beat:note
  const SONG = [
    ["G2", "D3 G3 B3 D4", "0:B4 1:D5 2:G5"],
    ["D2", "A2 D3 F#3 A3", "0:F#5 1.5:E5 2:D5"],
    ["E2", "B2 E3 G3 B3", "0:E5 1:B4 2:E5 3:G5"],
    ["C2", "G2 C3 E3 G3", "0:E5 2:D5 3:C5"],
    ["G2", "D3 G3 B3 D4", "0:B4 1:D5 2:B5"],
    ["C2", "G2 C3 E3 G3", "0:A5 1.5:G5 2:E5"],
    ["D2", "A2 D3 F#3 A3", "0:D5 1:E5 2:F#5 3:A5"],
    ["G2", "D3 G3 B3 D4", "0:G5"],
  ];

  window.Music = class {
    constructor(ctx) {
      this.ctx = ctx;
      const limit = ctx.createDynamicsCompressor();
      limit.threshold.value = -12; limit.ratio.value = 5;
      this.out = ctx.createGain(); this.out.gain.value = 0.9;
      this.out.connect(limit).connect(ctx.destination);
      // a big soft room made from fading noise
      const n = ctx.sampleRate * 3.5, room = ctx.createBuffer(2, n, ctx.sampleRate);
      for (let c = 0; c < 2; c++) {
        const d = room.getChannelData(c); let low = 0;
        for (let i = 0; i < n; i++) {
          const k = i / n;
          low += (Math.random() * 2 - 1 - low) * (0.75 - 0.6 * k);
          d[i] = low * (1 - k) ** 3 * Math.min(1, i / 400);
        }
      }
      const verb = ctx.createConvolver(); verb.buffer = room;
      this.wet = ctx.createGain(); this.wet.gain.value = 0.9;
      this.wet.connect(verb).connect(this.out);
      this.pads = ctx.createGain(); this.pads.connect(this.out); this.pads.connect(this.wet);
      this.next = ctx.currentTime + 0.05; this.bar = 0; this.song = null;
    }
    tone(f, at, peak, attack, fall, type = "sine", to = null, pan = 0) {
      const { ctx } = this, o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type; o.frequency.value = f;
      g.gain.setValueAtTime(0, at);
      g.gain.linearRampToValueAtTime(peak, at + attack);
      g.gain.setTargetAtTime(0, at + attack, fall);
      o.connect(g);
      let end = g;
      if (pan) { end = ctx.createStereoPanner(); end.pan.value = pan; g.connect(end); }
      if (to) end.connect(to); else { end.connect(this.out); end.connect(this.wet); }
      o.start(at); o.stop(at + attack + fall * 6);
    }
    bell(note, at = this.ctx.currentTime, loud = 1, pan = 0) {
      const f = hz(note);
      this.tone(f, at, 0.17 * loud, 0.004, 0.55, "sine", null, pan);
      this.tone(f * 2.004, at, 0.05 * loud, 0.003, 0.3, "sine", null, pan);
      this.tone(f * 3.01, at, 0.035 * loud, 0.002, 0.12, "sine", null, pan);
    }
    keys(note, at, loud) {
      const f = hz(note);
      this.tone(f, at, 0.13 * loud, 0.008, 0.6);
      this.tone(f * 2, at, 0.05 * loud, 0.006, 0.35);
      this.tone(f * 3, at, 0.02 * loud, 0.005, 0.2);
    }
    pad(notes, at, long, loud) {
      const { ctx } = this;
      notes.forEach((n, i) => [-4, 4].forEach(cents => {
        const o = ctx.createOscillator(), g = ctx.createGain(), f = ctx.createBiquadFilter();
        o.type = "triangle"; o.frequency.value = hz(n); o.detune.value = cents;
        f.type = "lowpass"; f.frequency.value = 900;
        const p = loud * (i ? 0.034 : 0.05);
        g.gain.setValueAtTime(0, at);
        g.gain.linearRampToValueAtTime(p, at + long * 0.35);
        g.gain.setValueAtTime(p, at + long * 0.75);
        g.gain.linearRampToValueAtTime(0, at + long * 1.25);
        o.connect(f).connect(g).connect(this.pads);
        o.start(at); o.stop(at + long * 1.3);
      }));
    }
    // shooting star
    whoosh() {
      const t = this.ctx.currentTime;
      ["B6", "G6", "E6", "D6", "B5"].forEach((n, i) => this.bell(n, t + i * 0.07, 0.3 - i * 0.03, 0.5 - i * 0.25));
    }
    begin() { this.song = Math.max(this.ctx.currentTime + 0.1, this.next - 1e9); this.next = this.song; this.bar = 0; }
    // call often; queues whatever starts in the next second
    tick() {
      const soon = this.ctx.currentTime + 1;
      if (this.next < this.ctx.currentTime - 0.5) this.next = this.ctx.currentTime + 0.05;
      while (this.next < soon) {
        const at = this.next;
        if (this.song === null) {
          this.pad(DRIFT[this.bar % 4].split(" "), at, 6, 1);
          this.next += 6;
        } else {
          // the song plays twice, then only the broken chords go on, quietly
          const i = this.bar % 8, calm = this.bar >= 16, [bass, chord, tune] = SONG[i], c = chord.split(" ");
          const loud = calm ? 0.55 : [0.75, 0.8, 0.9, 0.9, 1, 1, 1.05, 0.9][i];
          this.pad([bass.replace("2", "3"), ...c.slice(1)], at, BAR, 0.9 * loud);
          this.keys(bass, at, 1.5 * loud);
          [0, 1, 2, 3, 2, 1, 2, 1].forEach((k, j) => this.keys(c[k], at + j * BEAT / 2, (j % 4 ? 0.6 : 0.8) * loud));
          if (!calm) for (const s of tune.split(" ")) {
            const [b, n] = s.split(":");
            this.bell(n, at + b * BEAT, 0.95 * loud, (b - 1.5) * 0.15);
          }
          this.next += BAR;
        }
        this.bar++;
      }
    }
  };
}
