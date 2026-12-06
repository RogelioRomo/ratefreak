using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace RateFreak.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class ProtectDemoFixtures : Migration
    {
        private static readonly string[] IdentityAndContentTables =
        [
            "user_media", "ratings", "reviews", "review_comments", "collections", "collection_items",
            "user_logins", "user_roles", "user_claims", "user_tokens", "account_recovery_states",
            "account_recovery_events", "account_data_grants", "account_export_budgets", "avatar_assets", "catalog_categories"
        ];
        private static readonly string[] ClassifiedTables = ["users", "media_items", "demo_accounts", "demo_fixture_media"];
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddCheckConstraint(
                name: "ck_demo_accounts_finite",
                table: "demo_accounts",
                sql: "isfinite(created_at) AND (expires_at IS NULL OR isfinite(expires_at)) AND (revoked_at IS NULL OR isfinite(revoked_at))");
            migrationBuilder.Sql("""
                CREATE FUNCTION demo_protect_fixtures() RETURNS trigger LANGUAGE plpgsql AS $$
                DECLARE
                    old_row jsonb;
                    new_row jsonb;
                    protected boolean := false;
                BEGIN
                    IF TG_OP <> 'INSERT' THEN old_row := to_jsonb(OLD); END IF;
                    IF TG_OP <> 'DELETE' THEN new_row := to_jsonb(NEW); END IF;
                    CASE TG_TABLE_NAME
                    WHEN 'demo_fixture_media' THEN protected := true;
                    WHEN 'demo_accounts' THEN
                        protected := COALESCE((old_row->>'is_fixture')::boolean, false)
                            OR COALESCE((new_row->>'is_fixture')::boolean, false);
                        IF TG_OP = 'UPDATE' AND NOT protected AND (
                            (old_row - 'revoked_at') IS DISTINCT FROM (new_row - 'revoked_at')
                            OR (old_row->>'revoked_at' IS NOT NULL
                                AND (old_row->>'revoked_at') IS DISTINCT FROM (new_row->>'revoked_at'))) THEN
                            RAISE EXCEPTION 'Original demo session identity, lifetime and revocation cannot be rewritten.'
                                USING ERRCODE = '23514', CONSTRAINT = 'ck_demo_session_immutable';
                        END IF;
                    WHEN 'users' THEN
                        SELECT EXISTS (SELECT 1 FROM demo_accounts WHERE is_fixture
                            AND user_id IN ((old_row->>'id')::uuid, (new_row->>'id')::uuid)) INTO protected;
                    WHEN 'media_items' THEN
                        SELECT EXISTS (SELECT 1 FROM demo_fixture_media
                            WHERE media_item_id IN ((old_row->>'id')::uuid, (new_row->>'id')::uuid)) INTO protected;
                    WHEN 'catalog_categories' THEN
                        protected := EXISTS (SELECT 1 FROM demo_instances)
                            AND (COALESCE((old_row->>'is_seeded')::boolean, false)
                                OR COALESCE((new_row->>'is_seeded')::boolean, false));
                    WHEN 'collection_items' THEN
                        SELECT EXISTS (SELECT 1 FROM collections c JOIN demo_accounts a ON a.user_id = c.owner_user_id
                            WHERE a.is_fixture AND c.id IN ((old_row->>'collection_id')::uuid, (new_row->>'collection_id')::uuid)) INTO protected;
                    ELSE
                        SELECT EXISTS (SELECT 1 FROM demo_accounts WHERE is_fixture
                            AND user_id IN ((old_row->>'user_id')::uuid, (new_row->>'user_id')::uuid,
                                (old_row->>'owner_user_id')::uuid, (new_row->>'owner_user_id')::uuid)) INTO protected;
                    END CASE;
                    IF protected THEN
                        RAISE EXCEPTION 'Curated demo fixtures are immutable.' USING ERRCODE = '23514', CONSTRAINT = 'ck_demo_fixture_immutable';
                    END IF;
                    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
                    RETURN NEW;
                END $$;
                """);
            foreach (var table in IdentityAndContentTables)
                migrationBuilder.Sql($"CREATE TRIGGER demo_fixture_immutable BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION demo_protect_fixtures()");
            foreach (var table in ClassifiedTables)
                migrationBuilder.Sql($"CREATE TRIGGER demo_fixture_immutable BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION demo_protect_fixtures()");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                DO $$ BEGIN
                    IF EXISTS (SELECT 1 FROM demo_instances) THEN
                        RAISE EXCEPTION 'Cannot downgrade a marked demo database. Preserve classification and fixture protection; use an explicitly authorized disposable-database rebuild instead.';
                    END IF;
                END $$;
                """);
            foreach (var table in IdentityAndContentTables.Concat(ClassifiedTables))
                migrationBuilder.Sql($"DROP TRIGGER demo_fixture_immutable ON {table}");
            migrationBuilder.Sql("DROP FUNCTION demo_protect_fixtures()");
            migrationBuilder.DropCheckConstraint(
                name: "ck_demo_accounts_finite",
                table: "demo_accounts");
        }
    }
}
