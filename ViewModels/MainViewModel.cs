using DetektorZwierzat.Core;
using DetektorZwierzat.Models;
using DetektorZwierzat.Services;
using System.Collections.ObjectModel;

namespace DetektorZwierzat.ViewModels
{
    public class MainViewModel : ViewModelBase
    {
        private readonly VideoService _videoService;
        private string _videoFolderPath = @"C:\Videos"; // Default path - can be changed

        public ObservableCollection<VideoInfo> Videos { get; } = new ObservableCollection<VideoInfo>();

        public RelayCommand LoadVideosCommand { get; }

        public string VideoFolderPath
        {
            get => _videoFolderPath;
            set => SetProperty(ref _videoFolderPath, value);
        }

        public MainViewModel()
        {
            _videoService = new VideoService();
            LoadVideosCommand = new RelayCommand(OnLoadVideos);
            
            // Load videos on startup
            LoadVideos();
        }

        private void OnLoadVideos(object? parameter)
        {
            LoadVideos();
        }

        private void LoadVideos()
        {
            Videos.Clear();
            var videos = _videoService.GetVideosFromFolder(VideoFolderPath);
            foreach (var video in videos)
            {
                Videos.Add(video);
            }
        }
    }
}
