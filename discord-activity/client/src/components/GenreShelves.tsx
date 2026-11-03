import React, { useRef } from 'react';
import { Play, ChevronRight, Music } from 'lucide-react';
import { GenreCategory, Track } from '../types';

interface GenreShelvesProps {
  genres: GenreCategory[];
  onPlayGenre: (genre: GenreCategory) => void;
  onPlayTrack: (track: Track) => void;
}

export const GenreShelves: React.FC<GenreShelvesProps> = ({
  genres,
  onPlayGenre,
  onPlayTrack,
}) => {
  const carouselRef = useRef<HTMLDivElement>(null);

  const scrollRight = () => {
    if (carouselRef.current) {
      carouselRef.current.scrollBy({ left: 340, behavior: 'smooth' });
    }
  };

  return (
    <section className="hero-genre-section">
      <div className="section-header">
        <h2>Choose a genre to get started</h2>
        <p>Your playlist will evolve based on what you like or skip.</p>
      </div>

      <div className="genre-carousel-wrap">
        <div className="genre-carousel" ref={carouselRef}>
          {genres.map((g) => (
            <div
              key={g.id}
              className="genre-card"
              onClick={() => onPlayGenre(g)}
              title={`Play ${g.title}`}
            >
              <div className={`genre-cover-wrap bg-gradient-to-br ${g.gradient}`}>
                {g.cover ? (
                  <img src={g.cover} alt={g.title} className="genre-cover-img" onError={(e) => { (e.target as any).style.display = 'none'; }} />
                ) : (
                  <Music size={38} color="#fff" style={{ opacity: 0.8 }} />
                )}

                <div className="genre-play-overlay">
                  <button
                    className="play-circle-btn"
                    onClick={(e) => {
                      e.stopPropagation();
                      onPlayGenre(g);
                    }}
                    title={`Play ${g.title}`}
                  >
                    <Play size={20} fill="#fff" />
                  </button>
                </div>
              </div>

              <div className="genre-info">
                <div className="genre-title">{g.title}</div>
                <div className="genre-sub">{g.tracks.length} curated tracks</div>
              </div>
            </div>
          ))}
        </div>

        {/* Right Scroll Arrow from reference screenshot */}
        <button className="scroll-arrow-btn" onClick={scrollRight} title="Scroll right">
          <ChevronRight size={20} />
        </button>
      </div>
    </section>
  );
};

