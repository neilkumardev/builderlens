import "server-only";
import { api } from "./api";
import type { Report } from "./types";

export const getProfile = async () => (await api<{ profile: Report | null }>("/profile")).profile;
