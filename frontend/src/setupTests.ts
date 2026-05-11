/**
 * Jest setup file for frontend tests.
 */
import '@testing-library/jest-dom';

const originalWarn = console.warn;
console.warn = (...args: Parameters<typeof console.warn>) => {
  const [first] = args;
  if (
    typeof first === 'string' &&
    first.includes('React Router Future Flag Warning')
  ) {
    return;
  }
  originalWarn.apply(console, args);
};

