using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace RateFreak.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class AddDemoMetadata : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "demo_instances",
                columns: table => new
                {
                    id = table.Column<int>(type: "integer", nullable: false),
                    instance_id = table.Column<Guid>(type: "uuid", nullable: false),
                    fixture_version = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_demo_instances", x => x.id);
                    table.UniqueConstraint("AK_demo_instances_instance_id", x => x.instance_id);
                    table.CheckConstraint("ck_demo_instances_identity", "instance_id <> '00000000-0000-0000-0000-000000000000'::uuid");
                    table.CheckConstraint("ck_demo_instances_singleton", "id = 1");
                    table.CheckConstraint("ck_demo_instances_version", "fixture_version >= 0");
                });

            migrationBuilder.CreateTable(
                name: "demo_accounts",
                columns: table => new
                {
                    user_id = table.Column<Guid>(type: "uuid", nullable: false),
                    instance_id = table.Column<Guid>(type: "uuid", nullable: false),
                    is_fixture = table.Column<bool>(type: "boolean", nullable: false),
                    session_id = table.Column<Guid>(type: "uuid", nullable: true),
                    created_at = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    revoked_at = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_demo_accounts", x => x.user_id);
                    table.CheckConstraint("ck_demo_accounts_lifecycle", "(is_fixture AND session_id IS NULL AND expires_at IS NULL AND revoked_at IS NULL)\nOR (NOT is_fixture AND session_id IS NOT NULL\n    AND session_id <> '00000000-0000-0000-0000-000000000000'::uuid\n    AND expires_at IS NOT NULL AND expires_at > created_at\n    AND (revoked_at IS NULL OR revoked_at >= created_at))");
                    table.ForeignKey(
                        name: "FK_demo_accounts_demo_instances_instance_id",
                        column: x => x.instance_id,
                        principalTable: "demo_instances",
                        principalColumn: "instance_id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_demo_accounts_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "demo_fixture_media",
                columns: table => new
                {
                    media_item_id = table.Column<Guid>(type: "uuid", nullable: false),
                    instance_id = table.Column<Guid>(type: "uuid", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_demo_fixture_media", x => x.media_item_id);
                    table.ForeignKey(
                        name: "FK_demo_fixture_media_demo_instances_instance_id",
                        column: x => x.instance_id,
                        principalTable: "demo_instances",
                        principalColumn: "instance_id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_demo_fixture_media_media_items_media_item_id",
                        column: x => x.media_item_id,
                        principalTable: "media_items",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_demo_accounts_expires_at_user_id",
                table: "demo_accounts",
                columns: new[] { "expires_at", "user_id" },
                filter: "NOT is_fixture");

            migrationBuilder.CreateIndex(
                name: "IX_demo_accounts_instance_id",
                table: "demo_accounts",
                column: "instance_id");

            migrationBuilder.CreateIndex(
                name: "IX_demo_accounts_session_id",
                table: "demo_accounts",
                column: "session_id",
                unique: true,
                filter: "session_id IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_demo_fixture_media_instance_id",
                table: "demo_fixture_media",
                column: "instance_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "demo_accounts");

            migrationBuilder.DropTable(
                name: "demo_fixture_media");

            migrationBuilder.DropTable(
                name: "demo_instances");
        }
    }
}
