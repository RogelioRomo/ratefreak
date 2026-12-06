using Microsoft.EntityFrameworkCore;
using RateFreak.Application.Collections;
using RateFreak.Domain.Catalog;
using RateFreak.Domain.Collections;
using RateFreak.Domain.PersonalMedia;
using RateFreak.Domain.Social;
using RateFreak.Infrastructure.Authentication;
using RateFreak.Infrastructure.Persistence;

namespace RateFreak.Infrastructure.Demo;

// Original fictional material and geometric sample artwork are MIT-licensed with
// this repository. No provider identities, imported metadata or remote art.
internal static class DemoFixtures
{
    private static readonly DateTimeOffset Epoch = new(2026, 1, 1, 12, 0, 0, TimeSpan.Zero);
    internal static Guid Id(int group, int ordinal) => Guid.Parse($"de000000-{group:x4}-0000-0000-{ordinal:x12}");
    private sealed record Title(string Type, string Name, string Description);
    private static readonly Title[] Titles =
    [
        new("movie", "The Last Lantern Ferry", "A night-shift ferryman carries one final passenger to an island that disappeared from every map."),
        new("movie", "Paper Satellites", "Two siblings build a cardboard observatory on their apartment roof and accidentally become the neighborhood's astronomers."),
        new("movie", "A Map of Quiet Rooms", "A sound archivist follows a trail of silent recordings through a coastal city."),
        new("movie", "Orchard at Low Tide", "An estranged family reunites to harvest an orchard revealed only when the sea retreats."),
        new("movie", "The Sunday Repair Club", "Five retired mechanics try to restore a bus before their town's annual midnight parade."),
        new("tv_show", "Station Marigold", "The small crew of a remote weather station receives forecasts dated exactly one year ahead."),
        new("tv_show", "Borrowed Windows", "Each episode follows an object passed between neighbors in a slowly changing courtyard."),
        new("tv_show", "Northbound After Rain", "A railway cook collects unfinished stories from passengers on the last seasonal train."),
        new("tv_show", "Municipal Moonlight", "The city's least celebrated department handles complaints about peculiar nighttime phenomena."),
        new("tv_show", "The Glasshouse Letters", "A greenhouse caretaker finds a new letter under the same seed tray every morning."),
        new("album", "Signals from the Kitchen", "A fictional collection of warm electronic sketches made from kettles, cutlery and late-night radio."),
        new("album", "Tidal Arithmetic", "Patient piano patterns and brushed percussion trace an imaginary coastline."),
        new("album", "Soft Machinery", "An invented chamber-pop ensemble turns workshop rhythms into small, bright songs."),
        new("album", "Atlas of Small Weather", "Seven instrumental postcards move from dry summer heat to the first winter frost."),
        new("album", "After the Last Tram", "A fictional nocturnal jazz quartet follows the empty tracks home."),
        new("song", "Apricot Radio", "A fictional three-minute pop tune about sending a message through an unreliable homemade transmitter."),
        new("song", "Seven Steps to Morning", "An original imaginary piano miniature with a slow-building handclap rhythm."),
        new("song", "Blue Hour Bicycle", "A fictional indie-folk song following a bicycle courier's last delivery."),
        new("song", "The Shape of Static", "An imaginary electronic single shaped around crackling percussion and a distant choir."),
        new("song", "Keep the Porch Light", "A fictional acoustic duet about returning to a familiar street."),
        new("video_game", "Mosslight Courier", "Deliver letters across a gentle woodland world by learning how each village tells time."),
        new("video_game", "The Clockwork Estuary", "Restore a network of tidal machines in an imaginary puzzle adventure."),
        new("video_game", "Pocket Observatory", "Build a miniature planetarium and map constellations invented by your visitors."),
        new("video_game", "Cloud Orchard", "Tend floating fruit trees while balancing weather, wind and curious sky creatures."),
        new("video_game", "A Thousand Tiny Bridges", "A fictional strategy game about connecting island communities without disturbing their rivers."),
        new("book", "An Index of Lost Gardens", "A fictional botanist's field notes gradually become a story about the people who planted each garden."),
        new("book", "The Cartographer's Teapot", "An imaginary cozy mystery in which every cup of tea reveals a different version of the town."),
        new("book", "Where the River Keeps Time", "A fictional family chronicle told through the changing measurements of a riverside clock."),
        new("book", "Instructions for a Gentle Storm", "An invented collection of speculative short stories about ordinary people negotiating unusual weather."),
        new("book", "The Museum of Unfinished Journeys", "A fictional night curator catalogs travelers' abandoned plans and starts completing them."),
    ];
    private static readonly (string Handle, string Name, string Bio)[] Profiles =
    [
        ("sample_fern", "Fern at the Window", "Fictional demo profile. Slow films, patient puzzles and books with maps."),
        ("sample_kit", "Kit Builds Things", "Fictional demo profile. Here for small worlds and satisfying endings."),
        ("sample_ada", "Ada After Hours", "Fictional demo profile. Late-night albums and one more chapter."),
        ("sample_sol", "Sol on the Train", "Fictional demo profile. Keeping a library of imaginary journeys."),
        ("sample_ren", "Ren Takes Notes", "Fictional demo profile. Always comparing the opening scene with the last."),
        ("sample_jo", "Jo in the Orchard", "Fictional demo profile. Gentle adventures and noisy guitars."),
        ("sample_ellis", "Ellis Collects Stories", "Fictional demo profile. Revisiting favorites and finding unexpected connections."),
    ];
    private static readonly string[] Impressions =
    [
        "A small, beautifully paced surprise. The quiet details stayed with me long after the ending.",
        "The middle takes its time, but I enjoyed the sense of place and the careful little connections between scenes. I would return to this on a rainy afternoon.",
        "An inviting idea with a few rough edges. The opening promised a little more than the ending delivered, though the atmosphere made the journey worthwhile.",
        "I went in expecting a simple diversion and found something much more thoughtful. The repeated images feel different on a second visit: what first seemed decorative becomes a way of showing how the characters notice each other. It asks for patience, especially near the middle, and rewards it with an ending that leaves room to think.",
        "Not quite my favorite, but there is a lovely central idea here. Glad I gave it a chance.",
    ];

    private static T Add<T>(RateFreakDbContext db, T entity, int group, int ordinal, int day) where T : class
    {
        var entry = db.Entry(entity);
        entry.Property("Id").CurrentValue = Id(group, ordinal);
        foreach (var property in new[] { "CreatedAt", "UpdatedAt" })
            entry.Property(property).CurrentValue = Epoch.AddDays(day);
        db.Add(entity);
        return entity;
    }

    public static async Task AddAsync(RateFreakDbContext db, Guid instanceId, CancellationToken ct)
    {
        for (var p = 0; p < Profiles.Length; p++)
        {
            var profile = Profiles[p];
            db.Users.Add(new AccountUser
            {
                Id = Id(1, p + 1), UserName = profile.Handle, NormalizedUserName = profile.Handle.ToUpperInvariant(),
                Email = profile.Handle + "@demo.invalid", NormalizedEmail = profile.Handle.ToUpperInvariant() + "@DEMO.INVALID",
                DisplayName = profile.Name, Bio = profile.Bio, CreatedAt = Epoch, UpdatedAt = Epoch, ProfileUpdatedAt = Epoch,
                // Identity checks lockout before passwords/failure counters. A
                // permanent fixture lockout makes refusal read-only as well as
                // keeping these credential-free identities unable to sign in.
                LockoutEnabled = true, LockoutEnd = DateTimeOffset.MaxValue,
                SecurityStamp = Guid.NewGuid().ToString("N"), ConcurrencyStamp = Guid.NewGuid().ToString("N")
            });
        }
        for (var i = 0; i < Titles.Length; i++)
        {
            var title = Titles[i];
            Add(db, new MediaItem(title.Type, title.Name, title.Description, new DateOnly(2020 + i % 6, 1 + i % 12, 10),
                $"/images/demo/{title.Type}.svg", """{"sample":true,"attribution":"Original fictional RateFreak demo content; MIT license."}"""), 2, i + 1, i);
        }
        await db.SaveChangesAsync(ct);
        for (var p = 0; p < Profiles.Length; p++)
        {
            for (var i = 0; i < Titles.Length; i++)
            {
                var ordinal = p * 30 + i + 1;
                var status = new[] { "planned", "in_progress", "completed", "paused", "dropped" }[(p + i) % 5];
                DateOnly? start = status == "planned" ? null : new DateOnly(2024 + i / 10, 1 + i % 12, 2);
                DateOnly? finish = status == "completed" ? start!.Value.AddDays(5) : null;
                Add(db, new LibraryEntry(Id(1, p + 1), Id(2, i + 1), status, start, finish), 3, ordinal, i + p);
                var rating = Add(db, new Rating(Id(1, p + 1), Id(2, i + 1), ((i + p) % 11) * 0.5m), 4, ordinal, i + p);
                if ((i + p) % 2 == 0)
                {
                    db.Entry(rating).Property(x => x.IsShared).CurrentValue = true;
                    db.Entry(rating).Property(x => x.SharedAt).CurrentValue = Epoch.AddDays(i + p);
                }
                if (i < 4 || (i + p) % 3 == 0)
                    Add(db, new Review(Id(1, p + 1), Id(2, i + 1), Impressions[(i + p) % Impressions.Length], (i + p) % 4 == 0), 5, ordinal, i + p);
            }
        }
        string[] names = ["Quiet evenings", "Small worlds, big ideas", "The long way home", "Rainy day shelf", "Stories with a pulse", "One more chapter"];
        for (var c = 0; c < names.Length; c++)
        {
            const string description = "A curated collection from a fictional demo member. All titles and activity are sample content.";
            if (CollectionValidation.Metadata(names[c], description, "public").Count != 0) throw new InvalidOperationException("Invalid bundled sample collection.");
            Add(db, new Collection(Id(1, c + 1), names[c], description, "public"), 6, c + 1, c);
            for (var i = 0; i < 8; i++) Add(db, new CollectionItem(Id(6, c + 1), Id(2, (c * 5 + i * 3) % 30 + 1), i), 7, c * 8 + i + 1, c);
        }
        for (var c = 1; c < 7; c++)
            Add(db, new ReviewComment(Id(1, c + 1), Id(5, c % 4 + 1), "Fictional sample discussion: I noticed that detail too. It gave the ending a different feeling on a second visit.", c % 2 == 0), 8, c, c + 1);
        await db.SaveChangesAsync(ct);
        // Classify only after all fixture content is inserted, in the same
        // transaction. From this point database triggers protect the fixture set.
        for (var p = 0; p < Profiles.Length; p++)
            db.Add(new DemoAccount { UserId = Id(1, p + 1), InstanceId = instanceId, IsFixture = true, CreatedAt = Epoch });
        for (var i = 0; i < Titles.Length; i++) db.Add(new DemoFixtureMedia { MediaItemId = Id(2, i + 1), InstanceId = instanceId });
        await db.SaveChangesAsync(ct);
    }
}
