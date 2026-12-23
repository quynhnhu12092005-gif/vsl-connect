import { useAuthSession } from '../../context/ThemeContext';

export function useRoomSession() {
  const { data: session, loading, error, refresh: retry } = useAuthSession();
  return { session, loading, error: error ?? '', retry };
}
