/** 마지막으로 받은 값 + 받은 시각. 오프라인일 때 화면에 보여 준다. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useRef, useState } from 'react';

export type Loaded<T> = { data: T | null; savedAt: number | null; loading: boolean; error: string | null; stale: boolean; reload: () => void };

/** key: 저장 이름(바뀌면 새로 불러옴), signal: 값이 바뀔 때마다 다시 불러옴(데모 가상 시각 등) */
export function useCachedFetch<T>(key: string | null, fetcher: () => Promise<T>, signal?: number): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const fetchRef = useRef(fetcher);
  fetchRef.current = fetcher;

  const load = useCallback(async () => {
    if (!key) return;
    setLoading(true);
    try {
      const v = await fetchRef.current();
      const now = Date.now();
      setData(v);
      setSavedAt(now);
      setError(null);
      AsyncStorage.setItem(`cache:${key}`, JSON.stringify({ v, t: now })).catch(() => {});
    } catch (e) {
      setError(e instanceof Error ? e.message : '알 수 없는 오류');
    } finally {
      setLoading(false);
    }
  }, [key]);

  useEffect(() => {
    if (!key) return;
    let alive = true;
    AsyncStorage.getItem(`cache:${key}`).then((raw) => {
      if (!alive || !raw) return;
      try {
        const { v, t } = JSON.parse(raw) as { v: T; t: number };
        setData((cur) => cur ?? v);
        setSavedAt((cur) => cur ?? t);
      } catch {}
    });
    return () => {
      alive = false;
    };
  }, [key]);

  useEffect(() => {
    load();
  }, [load, signal]);

  return { data, savedAt, loading, error, stale: !!error && !!data, reload: load };
}
