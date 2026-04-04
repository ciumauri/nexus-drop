import { redirect } from "next/navigation";

/** Rotas antigas `/inventory` → catálogo em `/produtos`. */
export default function InventoryRedirectPage() {
  redirect("/produtos");
}
