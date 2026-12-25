const TARGET_RATE = 16000;
const PACKET_SAMPLES = 1600;

class PCM16CaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.pending = new Float32Array(0);
    this.position = 0;
    this.packet = new Int16Array(PACKET_SAMPLES);
    this.packetOffset = 0;
    this.frames = 0;
  }

  process(inputs) {
    const channels = inputs[0];
    if (!channels?.length || !channels[0]?.length) return true;

    const frames = channels[0].length;
    const mono = new Float32Array(frames);
    if (channels.length === 1) {
      mono.set(channels[0]);
    } else {
      for (let i = 0; i < frames; i += 1) {
        let sum = 0;
        for (let channel = 0; channel < channels.length; channel += 1) {
          sum += channels[channel][i] || 0;
        }
        mono[i] = sum / channels.length;
      }
    }

    const input = new Float32Array(this.pending.length + mono.length);
    input.set(this.pending);
    input.set(mono, this.pending.length);

    const step = sampleRate / TARGET_RATE;
    let position = this.position;
    let sumSquares = 0;
    let sampleCount = 0;

    while (position + 1 < input.length) {
      const leftIndex = Math.floor(position);
      const fraction = position - leftIndex;
      const sample = input[leftIndex] * (1 - fraction) + input[leftIndex + 1] * fraction;
      const bounded = Math.max(-1, Math.min(1, sample));
      const pcmValue = bounded < 0 ? bounded * 32768 : bounded * 32767;

      this.packet[this.packetOffset] = pcmValue;
      this.packetOffset += 1;
      sumSquares += bounded * bounded;
      sampleCount += 1;

      if (this.packetOffset === PACKET_SAMPLES) {
        const ready = this.packet;
        this.port.postMessage({ type: "audio", buffer: ready.buffer }, [ready.buffer]);
        this.packet = new Int16Array(PACKET_SAMPLES);
        this.packetOffset = 0;
      }

      position += step;
    }

    const consumed = Math.min(input.length, Math.floor(position));
    this.pending = input.slice(consumed);
    this.position = position - consumed;

    this.frames += 1;
    if (this.frames % 8 === 0) {
      const level = sampleCount ? Math.sqrt(sumSquares / sampleCount) : 0;
      this.port.postMessage({ type: "level", level });
    }

    return true;
  }
}

registerProcessor("pcm16-capture", PCM16CaptureProcessor);

