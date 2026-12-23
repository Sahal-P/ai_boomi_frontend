import type { Metadata } from "next";
import { CategoriesScreen } from "@/components/categories/categories-screen";

export const metadata: Metadata = { title: "Your categories" };

export default function CategoriesPage() {
  return <CategoriesScreen />;
}
