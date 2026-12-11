import { Pagination } from "@/components/ui/pagination";
import type {StaffPagingProps} from '../interfaces/moderation';
export function StaffPaging({page,totalPages,href}:StaffPagingProps){return <Pagination page={page} totalPages={totalPages} href={href} label="Moderation pages" />;}
