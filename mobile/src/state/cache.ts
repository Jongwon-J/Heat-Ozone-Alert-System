/** 마지막으로 받은 값 + 받은 시각. 오프라인일 때 화면에 보여 준다. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect, useRef, useState } from 'react';

export type Loaded<T> = { data: T | null; savedAt: number | null; loading: boolean; error: string | null; stale: boolean; reload: () => void };

/**
 * key: 저장 이름(바뀌면 화면 값을 비우고 그 key의 저장값부터 보여 줌), signal: 바뀔 때마다 다시 불러옴.
 * 늦게 도착한 이전 요청(이전 key·이전 시각)은 버린다(2차 리뷰 A2).
 */
export function useCachedFetch<T>(key: string | null, fetcher: () => Promise<T>, signal?: number): Loaded<T> {
  const [data, setData] = useState<T | null>(null);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const fetchRef = useRef(fetcher);
  fetchRef.current = fetcher;
  const keyRef = useRef(key);
  const seq = useRef(0);
  const fresh = useRef(false);     // 이 key로 서버 값을 한 번이라도 받았는지(저장값이 덮어쓰지 않게)

  const load = useCallback(async () => {
    if (!key) return;
    const my = ++seq.current;
    setLoading(true);
    try {
      const v = await fetchRef.current();
      if (my !== seq.current || key !== keyRef.current) return;
      const now = Date.now();
      fresh.current = true;
      setData(v);
      setSavedAt(now);
      setError(null);
      AsyncStorage.setItem(`cache:${key}`, JSON.stringify({ v, t: now })).catch(() => {});
    } catch (e) {
      if (my !== seq.current || key !== keyRef.current) return;
      setError(e instanceof Error ? e.message : '알 수 없는 오류');
    } finally {
      if (my === seq.current) setLoading(false);
    }
  }, [key]);

  useEffect(() => {
    keyRef.current = key;
    fresh.current = false;
    setData(null);
    setSavedAt(null);
    setError(null);
    if (!key) return;
    let alive = true;
    AsyncStorage.getItem(`cache:${key}`).then((raw) => {
      if (!alive || !raw || fresh.current || keyRef.current !== key) return;
      try {
        const { v, t } = JSON.parse(raw) as { v: T; t: number };
        setData(v);
        setSavedAt(t);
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
