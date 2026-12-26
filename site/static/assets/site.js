class Tabs {
  constructor(root) {
    this.root = root;
    this.list = root.querySelector("[role=tablist]");
    this.tabs = Array.from(root.querySelectorAll("[role=tab]"));
    this.panels = Array.from(root.querySelectorAll("[role=tabpanel]"));
  }

  mount() {
    this.list.hidden = false;

    this.tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => this.select(index));
      tab.addEventListener("keydown", (event) => this.move(event, index));
    });

    this.select(0, { focus: false });
    this.root.classList.add("is-ready");
  }

  select(index, { focus = true } = {}) {
    this.tabs.forEach((tab, position) => {
      const active = position === index;

      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      this.panels[position].hidden = !active;
    });

    if (focus) {
      this.tabs[index].focus();
    }
  }

  move(event, index) {
    const steps = {
      ArrowRight: 1,
      ArrowLeft: -1,
    };

    const jumps = {
      Home: 0,
      End: this.tabs.length - 1,
    };

    if (event.key in steps) {
      event.preventDefault();
      this.select((index + steps[event.key] + this.tabs.length) % this.tabs.length);
    }

    if (event.key in jumps) {
      event.preventDefault();
      this.select(jumps[event.key]);
    }
  }
}


class CopyButton {
  constructor(button) {
    this.button = button;
    this.label = button.textContent;
  }

  mount() {
    this.button.addEventListener("click", () => this.copy());
  }

  async copy() {
    try {
      await navigator.clipboard.writeText(this.button.dataset.copy);
      this.flash("Copied");
    } catch {
      this.flash("Select it");
    }
  }

  flash(text) {
    this.button.textContent = text;
    window.setTimeout(() => {
      this.button.textContent = this.label;
    }, 1600);
  }
}


class FittedFrame {
  static NARROW = 520;

  static LARGEST = 1.4;

  constructor(frame) {
    this.frame = frame;
    this.holder = frame.parentElement;
    this.limit = "grow" in frame.dataset ? FittedFrame.LARGEST : 1;

    this.wide = {
      src: frame.getAttribute("src"),
      width: Number(frame.getAttribute("width")),
      height: Number(frame.getAttribute("height")),
    };

    this.compact = frame.dataset.compact
      ? {
          src: frame.dataset.compact,
          width: Number(frame.dataset.compactWidth),
          height: Number(frame.dataset.compactHeight),
        }
      : this.wide;
  }

  mount() {
    new ResizeObserver(([entry]) => this.fit(entry.contentRect.width)).observe(this.holder);
  }

  use(canvas) {
    if (this.canvas === canvas) {
      return;
    }

    this.canvas = canvas;

    if (this.frame.getAttribute("src") !== canvas.src) {
      this.frame.setAttribute("src", canvas.src);
    }

    Object.assign(this.frame.style, {
      width: `${canvas.width}px`,
      height: `${canvas.height}px`,
      aspectRatio: "auto",
      transformOrigin: "0 0",
    });
  }

  fit(available) {
    if (!available) {
      return;
    }

    this.use(available < FittedFrame.NARROW ? this.compact : this.wide);

    const scale = Math.min(this.limit, available / this.canvas.width);

    this.frame.style.transform = `scale(${scale})`;
    this.holder.style.height = `${this.canvas.height * scale}px`;
  }
}


const CALM = window.matchMedia("(prefers-reduced-motion: reduce)");


class Counter {
  static DURATION = 1100;

  constructor(element) {
    this.element = element;
    this.text = element.textContent.trim();
    this.match = this.text.match(/^\d[\d,]*(?:\.(\d+))?$/);
  }

  mount() {
    if (!this.match || CALM.matches || !("IntersectionObserver" in window)) {
      return;
    }

    this.target = Number(this.text.replace(/,/g, ""));
    this.decimals = (this.match[1] || "").length;
    this.grouped = this.text.includes(",");

    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        observer.disconnect();
        this.run();
      }
    });

    observer.observe(this.element);
  }

  format(value) {
    return value.toLocaleString("en-US", {
      minimumFractionDigits: this.decimals,
      maximumFractionDigits: this.decimals,
      useGrouping: this.grouped,
    });
  }

  run() {
    const start = performance.now();
    const width = this.element.getBoundingClientRect().width;

    this.element.style.minWidth = `${width}px`;

    const step = (now) => {
      const progress = Math.min(1, (now - start) / Counter.DURATION);
      const eased = 1 - Math.pow(1 - progress, 3);

      this.element.textContent = this.format(this.target * eased);

      if (progress < 1) {
        window.requestAnimationFrame(step);
        return;
      }

      this.element.textContent = this.text;
      this.element.style.minWidth = "";
    };

    window.requestAnimationFrame(step);
  }
}


const REGISTRY = [
  ["[data-tabs]", Tabs],
  ["[data-copy]", CopyButton],
  [".window-frame", FittedFrame],
  ["[data-count]", Counter],
];


for (const [selector, Component] of REGISTRY) {
  document.querySelectorAll(selector).forEach((element) => new Component(element).mount());
}
