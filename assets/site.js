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
  constructor(frame) {
    this.frame = frame;
    this.width = Number(frame.getAttribute("width"));
    this.height = Number(frame.getAttribute("height"));
  }

  mount() {
    const holder = document.createElement("div");

    holder.className = "window-viewport";
    this.frame.before(holder);
    holder.append(this.frame);

    Object.assign(this.frame.style, {
      width: `${this.width}px`,
      height: `${this.height}px`,
      aspectRatio: "auto",
      transformOrigin: "0 0",
    });

    new ResizeObserver(([entry]) => this.fit(holder, entry.contentRect.width)).observe(holder);
  }

  fit(holder, available) {
    const scale = Math.min(1, available / this.width);

    this.frame.style.transform = `scale(${scale})`;
    holder.style.height = `${this.height * scale}px`;
  }
}


const REGISTRY = [
  ["[data-tabs]", Tabs],
  ["[data-copy]", CopyButton],
  [".window-frame", FittedFrame],
];


for (const [selector, Component] of REGISTRY) {
  document.querySelectorAll(selector).forEach((element) => new Component(element).mount());
}
