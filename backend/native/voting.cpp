// Vote par décalage temporel : cœur du moteur de recherche audio.
//
// Entrée : une liste de correspondances (media_id, decalage), où
//          decalage = instant dans le morceau - instant dans l'extrait.
// Si l'extrait vient bien du morceau, un grand nombre de correspondances
// partagent le même décalage. Le bruit, lui, se répartit au hasard.
//
// Complexité : O(n) en moyenne grâce à une table de hachage à adressage ouvert.

#include <cstddef>
#include <cstdint>
#include <unordered_map>
#include <vector>

namespace {

struct Slot {
    std::uint64_t key = 0;
    std::int32_t count = 0;  // 0 = case libre
};

inline std::uint64_t mix(std::uint64_t x) {
    // Finaliseur de splitmix64 : disperse bien des clés presque consécutives.
    x ^= x >> 30;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27;
    x *= 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct Best {
    std::int32_t votes;
    std::int32_t offset;
};

}  // namespace

extern "C" {

// Écrit, pour chaque média, son meilleur décalage et le nombre de votes.
// Renvoie le nombre de médias écrits, ou -1 si les tampons sont trop petits.
std::int32_t ef_vote(const std::int32_t* media, const std::int32_t* offset, std::size_t n,
                     std::int32_t* out_media, std::int32_t* out_offset, std::int32_t* out_votes,
                     std::size_t capacity) {
    if (n == 0) return 0;

    std::size_t size = 16;
    while (size < n * 2) size <<= 1;  // taux de remplissage <= 50 %
    const std::size_t mask = size - 1;
    std::vector<Slot> table(size);
    std::unordered_map<std::int32_t, Best> best;

    for (std::size_t i = 0; i < n; ++i) {
        const std::uint64_t key =
            (static_cast<std::uint64_t>(static_cast<std::uint32_t>(media[i])) << 32) |
            static_cast<std::uint32_t>(offset[i]);
        std::size_t pos = mix(key) & mask;
        while (table[pos].count != 0 && table[pos].key != key) pos = (pos + 1) & mask;
        table[pos].key = key;
        const std::int32_t votes = ++table[pos].count;

        auto [it, inserted] = best.try_emplace(media[i], Best{votes, offset[i]});
        // À égalité de votes, on garde le plus petit décalage : résultat déterministe.
        if (!inserted && (votes > it->second.votes ||
                          (votes == it->second.votes && offset[i] < it->second.offset))) {
            it->second = Best{votes, offset[i]};
        }
    }

    if (best.size() > capacity) return -1;
    std::int32_t written = 0;
    for (const auto& [id, b] : best) {
        out_media[written] = id;
        out_offset[written] = b.offset;
        out_votes[written] = b.votes;
        ++written;
    }
    return written;
}

}  // extern "C"
