export interface MenuAction {
  readonly label: () => string;
  readonly run: () => void;
  /** Close the menu after running. */
  readonly closes?: boolean;
}

export interface TouchMenuOptions {
  readonly dialog: HTMLDialogElement | null;
  readonly openButton: HTMLElement | null;
  readonly actions: readonly MenuAction[];
  readonly sensitivity: () => number;
  readonly onSensitivity: (value: number) => void;
  readonly onOpenChange: (open: boolean) => void;
}

/** Touch stand-in for the keyboard-only hotkeys, built on the native modal `<dialog>`. */
export class TouchMenu {
  private readonly dialog: HTMLDialogElement | null;

  constructor(options: TouchMenuOptions) {
    const { dialog } = options;
    this.dialog = dialog;
    if (!dialog) return;

    const card = document.createElement('div');
    card.className = 'touch-menu-card';

    const refreshers: (() => void)[] = [];
    const addButton = (label: () => string, onClick: () => void): void => {
      const button = document.createElement('button');
      button.type = 'button';
      button.addEventListener('click', () => {
        onClick();
        for (const refresh of refreshers) refresh();
      });
      refreshers.push(() => {
        button.textContent = label();
      });
      card.appendChild(button);
    };

    addButton(
      () => 'Resume',
      () => dialog.close(),
    );
    for (const action of options.actions) {
      addButton(action.label, () => {
        action.run();
        if (action.closes) dialog.close();
      });
    }

    const sensitivity = document.createElement('label');
    sensitivity.textContent = 'Look speed';
    const range = document.createElement('input');
    range.type = 'range';
    range.min = '0.4';
    range.max = '2.5';
    range.step = '0.1';
    range.addEventListener('input', () => options.onSensitivity(Number(range.value)));
    sensitivity.appendChild(range);
    card.appendChild(sensitivity);
    dialog.appendChild(card);

    options.openButton?.addEventListener('click', () => {
      for (const refresh of refreshers) refresh();
      range.value = String(options.sensitivity());
      options.onOpenChange(true);
      dialog.showModal();
    });
    dialog.addEventListener('close', () => options.onOpenChange(false));
    // A tap on the backdrop targets the dialog itself.
    dialog.addEventListener('click', (e) => {
      if (e.target === dialog) dialog.close();
    });
  }

  get isOpen(): boolean {
    return this.dialog?.open ?? false;
  }
}
