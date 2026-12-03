import { useEffect, useState } from "react";
import { Sidebar, SidebarBody, SidebarLink } from "./sidebar";
import {
  IconArrowLeft,
  IconHome,
  IconUsersPlus,
  IconUser,
  IconUserFilled,
  IconMessage,
  IconShieldLock,
} from "@tabler/icons-react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { useRecoilState, useRecoilValue } from "recoil";
import { user } from "../../recoil/atom";
import { cn } from "../../lib/utils";
import MainDashboard from "./MainDashboard";
import api from "../../lib/api";
import logo from "../../assets/logo.png";

export default function Dashboar() {
  const [open, setOpen] = useState(false);
  const [userState, setUserState] = useRecoilState(user);

  const links = [
    {
      label: "Dashboard",
      href: "/dashboard",
      icon: (
        <IconHome className="text-neutral-700 dark:text-neutral-200 h-5 w-5 flex-shrink-0" />
      ),
    },
    {
      label: "Chat",
      href: "/dashboard/chat",
      icon: (
        <IconMessage className="text-neutral-700 dark:text-neutral-200 h-5 w-5 flex-shrink-0" />
      ),
    },
    {
      label: "Profile",
      href: "/dashboard/profile",
      icon: (
        <IconUser className="text-neutral-700 dark:text-neutral-200 h-5 w-5 flex-shrink-0" />
      ),
    },
    {
      label: "Request",
      href: "/dashboard/request",
      icon: (
        <IconUsersPlus className="text-neutral-700 dark:text-neutral-200 h-5 w-5 flex-shrink-0" />
      ),
    },
    ...(userState.role === "ADMIN"
      ? [
          {
            label: "Admin Portal",
            href: "/admin",
            icon: (
              <IconShieldLock className="text-red-500 dark:text-red-400 h-5 w-5 flex-shrink-0" />
            ),
          },
        ]
      : []),
    {
      label: "Logout",
      href: "/logout",
      icon: (
        <IconArrowLeft className="text-neutral-700 dark:text-neutral-200 h-5 w-5 flex-shrink-0" />
      ),
    },
  ];

  useEffect(() => {
    api
      .get("/api/getuserdetails")
      .then((res) => {
        if (res.data?.user) {
          setUserState(res.data.user);
        }
      })
      .catch((err) => {
        console.error("Failed to fetch user details:", err);
      });
  }, [setUserState]);

  return (
    <div
      className={cn(
        "rounded-md flex flex-col md:flex-row bg-gray-100 dark:bg-neutral-800 w-full flex-1 mx-auto border border-neutral-200 dark:border-neutral-700 overflow-hidden",
        "h-screen m-0 w-screen p-0"
      )}
    >
      <Sidebar open={open} setOpen={setOpen}>
        <SidebarBody className="justify-between gap-10 bg-cyan-200">
          <div className="flex flex-col flex-1 overflow-y-auto overflow-x-hidden">
            {open ? <Logo /> : <LogoIcon />}
            <div className="mt-8 flex flex-col gap-2">
              {links.map((link, idx) => (
                <SidebarLink key={idx} link={link} />
              ))}
            </div>
          </div>
          <div>
            <SidebarLink
              link={{
                label: `${userState.name} ${userState.role === "ADMIN" ? "(Admin)" : ""}`,
                href: "/dashboard/profile",
                icon: <IconUserFilled />,
              }}
            />
          </div>
        </SidebarBody>
      </Sidebar>
      <Dashboard />
    </div>
  );
}

export const Logo = () => {
  return (
    <Link
      to="#"
      className="font-normal flex space-x-2 items-center text-sm text-black py-1 relative z-20"
    >
      <img src={logo} alt="logo" className="w-8" />
      <motion.span
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="text-2xl font-logo text-slate-60"
      >
        Connectify
      </motion.span>
    </Link>
  );
};

export const LogoIcon = () => {
  return (
    <Link
      to="#"
      className="font-normal flex space-x-2 items-center text-sm text-black py-1 relative z-20"
    >
      <img src={logo} alt="logo" className="w-8" />
    </Link>
  );
};

const Dashboard = () => {
  const userState = useRecoilValue(user);

  if (userState._id === "")
    return (
      <div className="flex flex-1">
        <div className="p-2 md:p-10 rounded-tl-2xl border border-neutral-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 flex flex-col gap-2 flex-1 w-full h-full">
          <div className="flex gap-2">
            {[...new Array(4)].map((i) => (
              <div
                key={"first-array" + i}
                className="h-20 w-full rounded-lg bg-gray-100 dark:bg-neutral-800 animate-pulse"
              ></div>
            ))}
          </div>
          <div className="flex gap-2 flex-1">
            {[...new Array(2)].map((i) => (
              <div
                key={"second-array" + i}
                className="h-full w-full rounded-lg bg-gray-100 dark:bg-neutral-800 animate-pulse"
              ></div>
            ))}
          </div>
        </div>
      </div>
    );
  else
    return (
      <div className="w-full h-full flex flex-col sm:flex-row">
        <MainDashboard />
      </div>
    );
};
