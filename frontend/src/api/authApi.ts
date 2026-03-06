import axiosClient from "./axiosClient";
import type {
  LoginCredentials,
  LoginResponse,
  AuthMeResponse,
  AuthUser,
  RegisterPayload,
  RegisterResponse,
} from "../types";

// POST /auth/login
// FastAPI OAuth2 requires x-www-form-urlencoded — URLSearchParams handles this.
// We immediately call /auth/me after login to confirm role server-side.
export async function login(credentials: LoginCredentials): Promise<AuthUser> {
  const formData = new URLSearchParams();
  formData.append("username", credentials.username);
  formData.append("password", credentials.password);

  const { data: tokenData } = await axiosClient.post<LoginResponse>(
    "/auth/login",
    formData,
    { headers: { "Content-Type": "application/x-www-form-urlencoded" } }
  );

  localStorage.setItem("access_token", tokenData.access_token);

  const { data: meData } = await axiosClient.get<AuthMeResponse>("/auth/me");

  return {
    id: meData.id,
    email: meData.email,
    role: meData.role,
    token: tokenData.access_token,
  };
}

// GET /auth/me
// Called on every app load to re-validate a persisted token.
// If this throws, the token is expired — caller handles cleanup.
export async function getMe(): Promise<AuthMeResponse> {
  const { data } = await axiosClient.get<AuthMeResponse>("/auth/me");
  return data;
}

// POST /auth/register
// Public endpoint — trainee role only, enforced by backend.
// Admin accounts are created exclusively via create_admin.py.
export async function register(
  payload: RegisterPayload
): Promise<RegisterResponse> {
  const { data } = await axiosClient.post<RegisterResponse>(
    "/auth/register",
    payload
  );
  return data;
}