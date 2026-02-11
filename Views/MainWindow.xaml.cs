using System.Text;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Documents;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Navigation;
using System.Windows.Shapes;
using DetektorZwierzat.ViewModels;

namespace DetektorZwierzat.Views
{
    /// <summary>
    /// Interaction logic for MainWindow.xaml
    /// </summary>
    public partial class MainWindow : Window
    {
        public MainWindow()
        {
            InitializeComponent();
            VideoPlayer.Volume = 1.0;
        }

        private bool _isPlaying = false;

        private void DataGrid_MouseDoubleClick(object sender, MouseButtonEventArgs e)
        {
            _isPlaying = false; // Reset state for new video
            TogglePlayButton_Click(sender, e);
        }

        private void VideoPlayer_MediaOpened(object sender, RoutedEventArgs e)
        {
            VideoPlayer.Play();
            _isPlaying = true;
        }

        private void VideoPlayer_MediaEnded(object sender, RoutedEventArgs e)
        {
            VideoPlayer.Stop();
            _isPlaying = false;
        }

        private void TogglePlayButton_Click(object sender, RoutedEventArgs e)
        {
            if (string.IsNullOrEmpty(VideoPlayer.Source?.ToString())) return;

            if (_isPlaying)
            {
                VideoPlayer.Pause();
                _isPlaying = false;
            }
            else
            {
                VideoPlayer.Play();
                _isPlaying = true;
            }
        }

        private void ResetButton_Click(object sender, RoutedEventArgs e)
        {
            VideoPlayer.Position = TimeSpan.Zero;
            VideoPlayer.Play();
            _isPlaying = true;
        }

        private void VolumeSlider_ValueChanged(object sender, RoutedPropertyChangedEventArgs<double> e)
        {
            if (VideoPlayer != null)
            {
                VideoPlayer.Volume = e.NewValue;
            }
        }
    }
}