import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ActionButton, ago, useNotify } from "./ui";
import { getUsers, updateUser, type AdminUser } from "./api";

export function UsersTab() {
  const qc = useQueryClient();
  const notify = useNotify();
  const users = useQuery({ queryKey: ["admin-users"], queryFn: () => getUsers() });
  const set = async (u: AdminUser, body: object, msg: string) => {
    await updateUser(u.id, body);
    notify(`${u.email}: ${msg}`, "ok");
    qc.invalidateQueries({ queryKey: ["admin-users"] });
  };
  return (
    <div className="tablewrap">
      <table className="dtable">
        <thead>
          <tr>
            <th>E-mail</th>
            <th>Role</th>
            <th>Status</th>
            <th>Joined</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {users.data?.map((u) => (
            <tr key={u.id}>
              <td>{u.email}</td>
              <td>
                <span className={`badge ${u.role === "admin" ? "ok" : ""}`}>{u.role}</span>
              </td>
              <td>
                <span className={`badge ${u.active ? "ok" : "bad"}`}>{u.active ? "active" : "disabled"}</span>
              </td>
              <td className="small muted">{ago(u.created_at)}</td>
              <td>
                <div className="actions">
                  <ActionButton
                    className="iconbtn"
                    run={() =>
                      set(
                        u,
                        { role: u.role === "admin" ? "user" : "admin" },
                        u.role === "admin" ? "now a regular user" : "now an admin",
                      )
                    }
                  >
                    {u.role === "admin" ? "Make user" : "Make admin"}
                  </ActionButton>
                  <ActionButton
                    className="iconbtn"
                    run={() => set(u, { is_active: !u.active }, u.active ? "disabled" : "enabled")}
                  >
                    {u.active ? "Disable" : "Enable"}
                  </ActionButton>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
