import { useAdminResource, type AuthSession } from '../../services/adminApi';

export function useRoomSession() {
  const { data: session, loading, error, refresh: retry } = useAdminResource<AuthSession>('/auth/me');
  return { session, loading, error: error ?? '', retry };
}
