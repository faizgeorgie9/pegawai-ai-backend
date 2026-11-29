// Shared test helpers: promise gates and one microtask flush inside act().
import { act } from '@testing-library/react'

// Promise.withResolvers() needs lib ES2024; the app's tsconfig targets ES2022, so the executor is the portable form.
export const deferred = <T,>() => {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

export const flush = () =>
  act(async () => {
    await Promise.resolve()
    await Promise.resolve()
  })
