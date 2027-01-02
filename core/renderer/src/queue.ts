/** Hàng chờ: mỗi lúc làm vài việc, việc gấp được làm trước việc thường. */
export class Queue {
  readonly #slots: number;
  #running = 0;
  readonly #urgent: (() => void)[] = [];
  readonly #normal: (() => void)[] = [];

  constructor(slots: number) {
    this.#slots = slots;
  }

  /** `signal`: nơi gọi bỏ cuộc thì việc chưa tới lượt không được làm nữa. */
  async run<T>(urgent: boolean, signal: AbortSignal, work: () => Promise<T>): Promise<T> {
    if (this.#running >= this.#slots) {
      await new Promise<void>((ready) => (urgent ? this.#urgent : this.#normal).push(ready));
    } else {
      this.#running += 1;
    }
    try {
      signal.throwIfAborted();
      return await work();
    } finally {
      // Nhường chỗ thẳng cho việc kế tiếp, nên số việc đang làm không đổi.
      const next = this.#urgent.shift() ?? this.#normal.shift();
      if (next) next();
      else this.#running -= 1;
    }
  }
}
