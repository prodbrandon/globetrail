/// <reference types="react" />
/// <reference types="react-dom" />

declare global {
  namespace JSX {
    interface IntrinsicElements {
      'l-grid': {
        size?: string | number;
        speed?: string | number;
        color?: string;
      };
      [elemName: string]: any;
    }
  }
}

export {};