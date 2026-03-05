
import axiosClient from "./axiosClient";
import type {
  LoginCredentials,
  LoginResponse,
  AuthMeResponse,
  AuthUser,
} from "../types";

// POST auth/login
export async function login(credentials: LoginCredentials): Promise<AuthUser> {
  const formData = new URLSearchParams();
  formData.append("username", credentials.username);
  formData.append("password", credentials.password);

  const { data: tokenData } = await axiosClient.post<LoginResponse>(
    "/auth/login",
    formData,
    { headers: { "Content-Type": "application/x-www-form-urlencoded" } }
  );

  // Persist token to localStorage so the request interceptor can read it
  localStorage.setItem("access_token", tokenData.access_token);

  // Immediately verify identity server-side — never trust the token payload alone
  const { data: meData } = await axiosClient.get<AuthMeResponse>("/auth/me");

  return {
    id: meData.id,
    email: meData.email,
    role: meData.role,
    token: tokenData.access_token,
  };
}

// GET /auth/me

export async function getMe(): Promise<AuthMeResponse> {
  const { data } = await axiosClient.get<AuthMeResponse>("/auth/me");
  return data;
}