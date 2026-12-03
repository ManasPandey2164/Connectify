import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { useRecoilState } from "recoil";
import { IconUser, IconMail, IconShieldCheck, IconCalendar, IconRefresh } from "@tabler/icons-react";
import { Button } from "@nextui-org/react";
import { useToast } from "@chakra-ui/react";
import { user } from "../../recoil/atom";
import api from "../../lib/api";

type ProfileData = {
  id: string;
  name: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at?: string | null;
};

export default function Profile() {
  const [userState, setUserState] = useRecoilState(user);
  const [profile, setProfile] = useState<ProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const toast = useToast();

  const loadProfile = async () => {
    setLoading(true);
    setLoadError("");
    try {
      const response = await api.get("/api/v1/users/me");
      const data = response.data?.user as ProfileData | undefined;
      if (!data) throw new Error("The server returned an empty profile.");
      setProfile(data);
      setUserState({
        ...userState,
        id: data.id,
        _id: data.id,
        name: data.name,
        email: data.email,
        role: data.role,
        is_active: data.is_active,
      });
    } catch (error: any) {
      const message = error.customMessage || error.response?.data?.detail || error.message || "Unable to load your profile.";
      setLoadError(message);
      toast({ title: "Profile could not be loaded", description: message, status: "error", duration: 3500, isClosable: true });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProfile();
    // Load once when the profile screen is opened.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="h-full w-full overflow-y-auto bg-slate-50 dark:bg-neutral-950 p-4 sm:p-8">
      <section className="mx-auto max-w-3xl">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-neutral-900 dark:text-white">My Profile</h1>
          <p className="mt-1 text-sm text-neutral-500">Your Connectify account information.</p>
        </div>

        {loading ? (
          <div className="rounded-2xl border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900 p-8 flex items-center gap-3 text-neutral-500">
            <span className="h-5 w-5 rounded-full border-2 border-cyan-500 border-t-transparent animate-spin" />
            Loading profile…
          </div>
        ) : loadError && !profile ? (
          <div className="rounded-2xl border border-red-200 dark:border-red-900 bg-white dark:bg-neutral-900 p-6">
            <p className="text-sm text-red-600 dark:text-red-400">{loadError}</p>
            <Button className="mt-4" color="primary" variant="flat" startContent={<IconRefresh size={16} />} onPress={() => void loadProfile()}>Try again</Button>
          </div>
        ) : profile ? (
          <div className="overflow-hidden rounded-2xl border border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900 shadow-sm">
            <div className="bg-gradient-to-r from-cyan-600 to-blue-700 px-6 py-8 sm:px-8">
              <div className="flex items-center gap-4">
                <div className="flex h-16 w-16 items-center justify-center rounded-full bg-white/20 text-2xl font-bold text-white ring-2 ring-white/40">
                  {(profile.name || "U").trim().slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <h2 className="truncate text-xl font-semibold text-white">{profile.name}</h2>
                  <p className="truncate text-sm text-cyan-50">{profile.email}</p>
                </div>
              </div>
            </div>

            <div className="grid gap-5 p-6 sm:grid-cols-2 sm:p-8">
              <ProfileField icon={<IconUser size={19} />} label="Full name" value={profile.name} />
              <ProfileField icon={<IconMail size={19} />} label="Email address" value={profile.email} />
              <ProfileField icon={<IconShieldCheck size={19} />} label="Account role" value={profile.role === "ADMIN" ? "Administrator" : "User"} />
              <ProfileField icon={<span className={`h-2.5 w-2.5 rounded-full ${profile.is_active ? "bg-green-500" : "bg-red-500"}`} />} label="Account status" value={profile.is_active ? "Active" : "Inactive"} />
              <ProfileField icon={<IconCalendar size={19} />} label="Member since" value={profile.created_at ? new Date(profile.created_at).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" }) : "Not available"} />
            </div>
            <div className="border-t border-neutral-100 dark:border-neutral-800 px-6 py-4 sm:px-8 flex justify-end">
              <Button color="primary" variant="flat" startContent={<IconRefresh size={16} />} onPress={() => void loadProfile()}>Refresh details</Button>
            </div>
          </div>
        ) : null}
      </section>
    </main>
  );
}

function ProfileField({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <div className="flex min-w-0 items-start gap-3">
      <div className="mt-0.5 text-cyan-600 dark:text-cyan-400">{icon}</div>
      <div className="min-w-0">
        <p className="text-xs font-medium uppercase tracking-wide text-neutral-400">{label}</p>
        <p className="mt-1 break-words text-sm font-medium text-neutral-800 dark:text-neutral-100">{value}</p>
      </div>
    </div>
  );
}
