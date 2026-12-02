import { SPEAKER_HZ, speakerFrequency } from './speaker.js';

/** Schedule the deterministic PC-speaker output on the browser's audio clock. */
export class BrowserSpeaker {
  context = null;
  muted = false;
  nextTime = 0;

  async enable() {
    if (this.muted) return;
    if (!this.context) {
      const context = new AudioContext(), oscillator = context.createOscillator(), gate = context.createGain();
      oscillator.type = 'square';
      gate.gain.value = 0;
      const filter = context.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.value = 3200;
      oscillator.connect(gate).connect(filter).connect(context.destination);
      oscillator.start();
      Object.assign(this, { context, oscillator, gate });
    }
    if (this.context.state !== 'running') await this.context.resume();
  }

  reset() {
    this.nextTime = 0;
    if (!this.context) return;
    const now = this.context.currentTime;
    this.oscillator.frequency.cancelScheduledValues(now);
    this.gate.gain.cancelScheduledValues(now);
    this.gate.gain.setValueAtTime(0, now);
  }

  play(spans) {
    if (this.muted || this.context?.state !== 'running' || !spans.length) return;
    const now = this.context.currentTime;
    if (this.nextTime > now + 0.5) this.reset();
    let time = this.nextTime > now ? this.nextTime : now + 0.025;
    for (const [divisor, ticks] of spans) {
      const frequency = speakerFrequency(divisor);
      const audible = frequency > 0 && frequency < this.context.sampleRate / 2;
      if (audible) this.oscillator.frequency.setValueAtTime(frequency, time);
      this.gate.gain.setValueAtTime(audible ? 0.12 : 0, time);
      time += ticks / SPEAKER_HZ;
    }
    this.gate.gain.setValueAtTime(0, time);
    this.nextTime = time;
  }
}
