
import axiosClient from "./axiosClient";
import type { UserAnalyticsResponse, AdminAnalyticsResponse } from "../types";

/**
 * GET /analytics/user/
 * Trainee only.
 * user_id is extracted from the JWT on the backend — we send nothing in the body.
 */
export async function getUserAnalytics(): Promise<UserAnalyticsResponse> {
  const { data } = await axiosClient.get<UserAnalyticsResponse>(
    "/analytics/user/"
  );
  return data;
}

/**
 * GET /analytics/admin/
 * Admin only. Backend returns 403 if called with a trainee JWT.
 */
export async function getAdminAnalytics(): Promise<AdminAnalyticsResponse> {
  const { data } = await axiosClient.get<AdminAnalyticsResponse>(
    "/analytics/admin/"
  );
  return data;
}